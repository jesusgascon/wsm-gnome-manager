"""Offline desktop feature tests. No real preferences, VM or notifications."""
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from escritorio import (DesktopPreferences, resource_profiles, saved_resource_profile, normalize,
                        notification_command, sharing_check, MAX_FAVORITES, resolution_choices, resolution_label)

class Resolutions(unittest.TestCase):
    def test_numeric_order_and_names(self):
        sizes = resolution_choices()
        self.assertEqual(sizes, ['1280x720', '1280x800', '1440x900', '1600x900', '1680x1050',
                                 '1920x1080', '1920x1200', '2560x1440', '2560x1600',
                                 '2880x1800', '3200x1800', '3840x2160'])
        self.assertEqual(resolution_label('1920x1080'), '1920 × 1080 · Full HD')
        self.assertEqual(resolution_label('3840x2160'), '3840 × 2160 · 4K UHD')
        for size in sizes:
            self.assertTrue(resolution_label(size).startswith(size.replace('x', ' × ') + ' · '))

    def test_profile_sizes_are_sorted_and_not_shared(self):
        sizes = resolution_choices('3360x1890', '800x600')
        self.assertEqual(sizes[0], '800x600')
        self.assertEqual(sizes[-3:], ['3200x1800', '3360x1890', '3840x2160'])
        self.assertEqual(resolution_label('3360x1890'), '3360 × 1890')
        self.assertEqual(resolution_choices('1920x1080', '1920x1080'), resolution_choices())
        self.assertEqual(resolution_choices('1366x768', '1366x768').count('1366x768'), 1)
        self.assertNotIn('3360x1890', resolution_choices())

    def test_invalid_sizes_are_ignored(self):
        for size in (None, {}, False, '1920 × 1080 · Full HD', '1x2', '1280x720\n'):
            self.assertEqual(resolution_choices(size, size), resolution_choices())


class Desktop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.profile = dict(root='/wsm', uuid='disk', vm_uuid='vm')
        self.prefs = DesktopPreferences(self.profile,self.directory)

    def test_persistent_by_identity(self):
        self.assertEqual(self.prefs.load()['favorites'],[])
        self.prefs.toggle('Com.Apple.Finder')
        self.assertEqual(DesktopPreferences(self.profile,self.directory).load()['favorites'],['com.apple.finder'])
        other = DesktopPreferences(dict(self.profile,vm_uuid='other'),self.directory)
        self.assertEqual(other.load()['favorites'],[])
        self.prefs.toggle('COM.APPLE.FINDER')
        self.assertEqual(self.prefs.load()['favorites'],[])
        self.assertEqual(self.prefs.path.stat().st_mode & 0o777,0o600)

    def test_only_confirmed_resolution_is_kept_for_this_profile(self):
        for value in (None, {}, False, '1920x1080\n', 'preview', '1x2'):
            self.assertIsNone(normalize(dict(working_resolution=value))['working_resolution'])
        self.prefs.save(dict(working_resolution='1920x1080'))
        self.assertEqual(self.prefs.toggle('finder')['working_resolution'],'1920x1080')
        other = DesktopPreferences(dict(self.profile,uuid='elsewhere'),self.directory)
        self.assertIsNone(other.load()['working_resolution'])

    def test_preferences_preserve_notifications(self):
        self.prefs.save(dict(favorites=['one'],notifications=False))
        self.assertFalse(self.prefs.toggle('two')['notifications'])
        self.assertEqual(self.prefs.load()['favorites'],['one','two'])

    def test_lab06_selection_is_opt_in_and_profile_local(self):
        self.assertIsNone(self.prefs.load()['lab06_selection'])
        self.prefs.save(dict(lab06_selection='1011'))
        self.prefs.toggle('finder')
        self.prefs.save(dict(working_resolution='3840x2160'))
        again = DesktopPreferences(self.profile, self.directory)
        self.assertEqual(again.load()['lab06_selection'], '1011')
        other = DesktopPreferences(dict(self.profile, vm_uuid='other'), self.directory)
        self.assertIsNone(other.load()['lab06_selection'])
        again.save(dict(lab06_selection=None))
        data = self.prefs.load()
        self.assertIsNone(data['lab06_selection'])
        self.assertEqual(data['working_resolution'], '3840x2160')
        self.assertEqual(data['favorites'], ['finder'])

    def test_lab06_selection_validation_and_concurrent_edit(self):
        for value in (True, 1011, '101', '1011\n', 'Lab05:101', '11111', 'abcd', [], {}):
            self.assertIsNone(normalize(dict(lab06_selection=value))['lab06_selection'])
        for n in range(16):
            bits = format(n, '04b')
            self.assertEqual(normalize(dict(lab06_selection=bits))['lab06_selection'], bits)
        initial = self.prefs.load()
        self.prefs.save(dict(lab06_selection='1011'))
        with self.assertRaises(RuntimeError):
            self.prefs.save(dict(lab06_selection='0011'), expected=initial)
        self.assertEqual(self.prefs.load()['lab06_selection'], '1011')

    def test_merge_unrelated_preferences_and_refuse_same_field_conflict(self):
        other = DesktopPreferences(self.profile, self.directory)
        original = self.prefs.load()
        other.toggle('extern')
        other.save(dict(update_interval=1440))
        self.prefs.save(dict(working_resolution='1920x1080'), expected=original)
        with self.assertRaises(RuntimeError):
            self.prefs.save(dict(update_interval=30), expected=original)
        self.assertEqual(other.load(), dict(original, favorites=['extern'], update_interval=1440,
                                            working_resolution='1920x1080'))

    def test_preferences_detect_writer_during_flush(self):
        self.prefs.toggle('first')
        other = DesktopPreferences(self.profile, self.directory)
        def edit(_):
            with self.assertRaises(RuntimeError):
                other.toggle('locked')
            other.path.write_text('{"favorites":["external"]}')
        with patch('escritorio.os.fsync', side_effect=edit), self.assertRaises(RuntimeError):
            self.prefs.toggle('second')
        self.assertEqual(self.prefs.load()['favorites'], ['external'])
        self.assertEqual(list(self.directory.iterdir()), [self.prefs.path])

    def test_update_interval_defaults_validation_and_persistence(self):
        self.assertEqual(self.prefs.load()['update_interval'],60)
        for invalid in (False,-1,15,'60',1.0,{}):
            self.assertEqual(normalize({'update_interval':invalid})['update_interval'],60)
        for allowed in (0,30,60,360,1440):
            self.prefs.save(dict(update_interval=allowed,notifications=False))
            self.assertEqual(self.prefs.toggle('finder')['update_interval'],allowed)
            self.assertFalse(self.prefs.load()['notifications'])
            self.prefs.toggle('finder')

    def test_symlink_refused(self):
        outside = self.directory/'outside'
        outside.write_text('keep')
        self.prefs.path.symlink_to(outside)
        self.assertEqual(self.prefs.load()['favorites'],[])
        with self.assertRaises(RuntimeError):
            self.prefs.toggle('finder')
        self.assertEqual(outside.read_text(),'keep')

    def test_invalid_favorites(self):
        self.assertEqual(normalize({'favorites':['a','A',12,'bad\nname','b']})['favorites'],['a','b'])
        with self.assertRaises(ValueError):
            self.prefs.toggle('x\x00')
        self.prefs.save({'favorites':[str(x) for x in range(MAX_FAVORITES)]})
        with self.assertRaises(ValueError):
            self.prefs.toggle('new')

    def test_maximum_utf8_favorites_round_trip(self):
        favorites = ['🎧'*509 + str(i) for i in range(MAX_FAVORITES)]
        self.prefs.save(dict(favorites=favorites, notifications=False))
        self.assertEqual(self.prefs.load()['favorites'], favorites)
        self.assertFalse(self.prefs.load()['notifications'])
        with self.assertRaises(ValueError):
            self.prefs.toggle('İ'*512)

    def test_reject_invalid_unicode_favorite(self):
        self.prefs.path.write_text(r'{"favorites":["\ud800","finder"]}')
        self.prefs.path.chmod(0o600)
        self.assertEqual(self.prefs.load()['favorites'],['finder'])
        self.assertEqual(self.prefs.toggle('music')['favorites'],['finder','music'])

    def test_bad_preferences_safe_defaults(self):
        self.prefs.path.write_text('{bad')
        self.prefs.path.chmod(0o600)
        self.assertEqual(self.prefs.load()['favorites'],[])
        self.prefs.toggle('finder')
        self.assertEqual(self.prefs.load()['favorites'],['finder'])

    def test_insecure_preferences_refused(self):
        self.prefs.save({'favorites':['finder']})
        self.prefs.path.chmod(0o660)
        self.assertEqual(self.prefs.load()['favorites'],[])
        with self.assertRaises(RuntimeError):
            self.prefs.toggle('music')

    def test_profiles_office_home_and_low_memory(self):
        office=resource_profiles(16,12*1024,16,14848)
        home=resource_profiles(16,32*1024,16,45*1024)
        self.assertEqual(office['eco'],(4,4))
        self.assertEqual(office['balanced'],(8,5))
        self.assertEqual(office['maximum'],(14,9))
        self.assertEqual(home['balanced'],(8,18))
        self.assertEqual(home['maximum'],(14,31))
        self.assertEqual(resource_profiles(8,4096,4,7168),{})
        for limits in (office,home):
            self.assertLessEqual(limits['eco'][0],limits['balanced'][0])
            self.assertLessEqual(limits['balanced'][1],limits['maximum'][1])

    def test_profiles_api_limits(self):
        for result in resource_profiles(3,5500,32,64*1024).values():
            self.assertLessEqual(result[0],3)
            self.assertLessEqual(result[1],5)
        with self.assertRaises(ValueError):
            resource_profiles('8',8192,8,16384)

    def test_saved_profile_matches_actual_and_keeps_choice(self):
        options={'eco':(2,4),'balanced':(4,6),'maximum':(6,9)}
        self.assertEqual(saved_resource_profile(options,6,9*1024),'maximum')
        self.assertEqual(saved_resource_profile(options,6,9*1024,'maximum'),'maximum')
        self.assertEqual(saved_resource_profile(options,4,6*1024,'maximum'),'custom')
        self.assertEqual(saved_resource_profile(options,6,9*1024,'custom'),'custom')
        self.assertEqual(saved_resource_profile(options,6,9*1024+256),'custom')
        options['balanced']=options['maximum']
        self.assertEqual(saved_resource_profile(options,6,9*1024),'custom')
        self.assertEqual(saved_resource_profile(options,6,9*1024,'balanced'),'balanced')

    def test_profile_preference_persistence_and_isolation(self):
        self.prefs.save(dict(performance_profile='maximum',notifications=False))
        self.assertEqual(self.prefs.toggle('finder')['performance_profile'],'maximum')
        self.assertEqual(DesktopPreferences(self.profile,self.directory).load()['performance_profile'],'maximum')
        other=DesktopPreferences(dict(self.profile,vm_uuid='other'),self.directory)
        self.assertIsNone(other.load()['performance_profile'])
        self.assertIsNone(normalize({'performance_profile':['maximum']})['performance_profile'])
        self.assertEqual(normalize({'performance_profile':'custom'})['performance_profile'],'custom')

    def test_notification_arguments_and_missing_dependency(self):
        with patch('escritorio.shutil.which',return_value='/usr/bin/notify-send'):
            args = notification_command('title','message',Path('/tmp/icon.png'))
            self.assertEqual(args[-3:],['--','title','message'])
        with patch('escritorio.shutil.which',return_value=None):
            self.assertIsNone(notification_command('x','y','z'))

    def reverse(self, kind='off',trusted=True,available=True):
        reverse=Mock()
        reverse.target=self.directory/'Mac'
        reverse.status.return_value=dict(kind=kind,available=available,trusted=trusted,trust_present=trusted)
        reverse.running.return_value={'running':True}
        reverse.endpoint.return_value=(2222,self.directory/'key')
        return reverse

    def test_assistant_ready_no_mutations(self):
        reverse=self.reverse()
        info=sharing_check(reverse,lambda:True)
        self.assertEqual((info['target'],info['ssh'],info['forward']),('ready','verified','on'))
        reverse.pins.assert_called_once()
        reverse.connect.assert_not_called()
        reverse.disconnect.assert_not_called()
        reverse.save_preferences.assert_not_called()

    def test_assistant_missing_trust_never_ssh(self):
        reverse=self.reverse(trusted=False)
        info=sharing_check(reverse,lambda:False)
        self.assertEqual((info['trust'],info['ssh']),('missing','unchecked'))
        reverse.endpoint.assert_not_called()

    def test_assistant_reports_mode_mismatch(self):
        reverse=self.reverse(kind='owned')
        reverse.status.return_value.update(readonly=False,mode_mismatch=True)
        data=sharing_check(reverse,lambda:True)
        self.assertTrue(data.get('mode_mismatch'))
        self.assertEqual((data['target'],data['ssh']),('mounted','unchecked'))
        reverse.endpoint.assert_not_called()

    def test_assistant_foreign_never_ssh(self):
        reverse=self.reverse(kind='foreign')
        self.assertEqual(sharing_check(reverse,lambda:False)['target'],'foreign')
        reverse.endpoint.assert_not_called()
        reverse.disconnect.assert_not_called()

    def test_assistant_protects_existing_paths(self):
        reverse=self.reverse()
        reverse.target.mkdir()
        (reverse.target/'important').write_text('keep')
        self.assertEqual(sharing_check(reverse,lambda:False)['target'],'occupied')
        self.assertEqual((reverse.target/'important').read_text(),'keep')
        reverse.connect.assert_not_called()

    def test_assistant_symlink_and_ssh_failure(self):
        reverse=self.reverse()
        reverse.target.symlink_to(self.directory,target_is_directory=True)
        reverse.pins.side_effect=RuntimeError('mismatch')
        info=sharing_check(reverse,lambda:False)
        self.assertEqual((info['target'],info['ssh']),('unsafe','failed'))
        reverse.connect.assert_not_called()

    def test_assistant_offline_and_missing_deps(self):
        reverse=self.reverse(available=False)
        reverse.running.return_value={}
        info=sharing_check(reverse,lambda:False)
        self.assertEqual(info['guest'],'offline')
        reverse.endpoint.assert_not_called()

    def test_assistant_volume_timeout_keeps_independent_checks(self):
        reverse = self.reverse()
        reverse.check.side_effect = subprocess.TimeoutExpired(['findmnt','private-path'],10)
        info = sharing_check(reverse, lambda:False)
        self.assertEqual((info['guest'],info['forward'],info['ssh']), ('unknown','off','unchecked'))
        self.assertNotIn('private-path',str(info))
        reverse.endpoint.assert_not_called()
