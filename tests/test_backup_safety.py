from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from bkmanager import backup, cli, mounts, snapshots
from bkmanager.config import load_group
from bkmanager.models import Group, Job, Schedule


class BackupSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.destination = self.root / "backup"
        self.job = Job("example", True, str(self.source), str(self.destination), 2)
        for name in ("log_info", "log_error", "out"):
            patcher = patch.object(backup, name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_existing_yaml_and_new_fields(self):
        config = self.root / "group.yaml"
        config.write_text("""
version: 1
id: servizi
enabled: true
description: Backup servizi
schedule: {type: daily, time: '03:00'}
jobs:
  - {id: containers, enabled: true, source: /srv/containers, destination: /backups/z420/containers, retention: 3}
  - id: guarded
    enabled: true
    source: /data/famiglia
    destination: /backups/z420/famiglia
    retention: 7
    destination_mountpoint: /backups
    destination_uuid: expected
    finally_hook: /usr/local/bin/restore.sh
""")
        jobs = load_group(config).jobs
        self.assertIsNone(jobs[0].destination_uuid)
        self.assertEqual(jobs[0].retention, 3)
        self.assertEqual(jobs[1].finally_hook, "/usr/local/bin/restore.sh")
        self.assertEqual(jobs[1].destination_uuid, "expected")

    def test_invalid_guard_and_retention(self):
        for kwargs in (
            {"destination_uuid": "test"},
            {"destination_mountpoint": "/backup"},
            {"destination_mountpoint": "/backup", "destination_uuid": ""},
            {"retention": 0},
            {"retention": -1},
            {"retention": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Job("bad", True, "/src", "/backup/job", **kwargs)
        with self.assertRaises(ValueError):
            Job("bad", True, "/src", "host:/backup/job",
                destination_mountpoint="/backup", destination_uuid="id")

    def guarded_job(self):
        return Job("guarded", True, str(self.source), str(self.destination),
                   destination_mountpoint=str(self.root), destination_uuid="expected")

    def test_missing_mount_and_wrong_uuid_before_hooks(self):
        job = self.guarded_job()
        for result in ("wrong", subprocess.CalledProcessError(1, ["findmnt"])):
            with self.subTest(result=result), patch.object(mounts, "_filesystem_uuid") as fs, patch.object(backup, "run_hook") as hook:
                if isinstance(result, Exception):
                    fs.side_effect = result
                else:
                    fs.return_value = result
                with self.assertRaises(RuntimeError):
                    backup.run_job(job)
                hook.assert_not_called()
                self.assertFalse(self.destination.exists())

    def test_nested_mount_wrong_uuid(self):
        with patch.object(mounts, "_filesystem_uuid", side_effect=["expected", "wrong"]):
            with self.assertRaises(RuntimeError):
                mounts.validate_destination(self.guarded_job())

    def test_mount_guard_accepts_missing_destination_on_right_disk(self):
        with patch.object(mounts, "_filesystem_uuid", return_value="expected") as fs:
            mounts.validate_destination(self.guarded_job())
            self.assertEqual(fs.call_count, 2)
            self.assertFalse(self.destination.exists())

    def test_symlink_escape_is_rejected(self):
        self.destination.symlink_to(self.root.parent)
        with patch.object(mounts, "_filesystem_uuid") as fs:
            with self.assertRaises(RuntimeError):
                mounts.validate_destination(self.guarded_job())
            fs.assert_not_called()

    def create_old_snapshot(self, name):
        p = self.destination / name
        p.mkdir(parents=True)
        return p

    def fake_rsync(self, cmd, **kwargs):
        self.assertEqual(cmd[0], "rsync")
        self.assertIn("-aHAXS", cmd)
        Path(cmd[-1]).joinpath("copied").write_text("ok")
        return subprocess.CompletedProcess(cmd, 0)

    def test_publish_only_success_and_link_dest(self):
        old = self.create_old_snapshot("20260101-010101")
        with patch.object(backup.subprocess, "run", side_effect=self.fake_rsync) as rsync:
            backup.run_job(self.job)
        self.assertIn(f"--link-dest=../{old.name}", rsync.call_args.args[0])
        entries = snapshots.list_snapshots(self.job.destination)
        self.assertEqual(len(entries), 2)
        self.assertTrue((entries[-1] / "copied").is_file())
        self.assertFalse(list(self.destination.glob(".partial-*")))

    def test_failure_leaves_partial_outside_retention_and_runs_finally(self):
        old = self.create_old_snapshot("20260101-010101")
        self.job.post_hook = "success"
        self.job.finally_hook = "restore"
        with patch.object(backup.subprocess, "run", side_effect=subprocess.CalledProcessError(23, ["rsync"])), patch.object(backup, "run_hook") as hook:
            with self.assertRaises(subprocess.CalledProcessError):
                backup.run_job(self.job)
        self.assertEqual([x.args[0] for x in hook.call_args_list], ["pre-hook", "finally-hook"])
        self.assertEqual(snapshots.list_snapshots(self.job.destination), [old])
        self.assertEqual(len(list(self.destination.glob(".partial-*"))), 1)

    def test_pre_hook_failure_runs_finally_but_not_rsync(self):
        self.job.pre_hook = "prepare"
        self.job.finally_hook = "restore"
        def hook(name, command):
            if name == "pre-hook":
                raise RuntimeError("prepare failed")
        with patch.object(backup, "run_hook", side_effect=hook) as hooks, patch.object(backup.subprocess, "run") as rsync:
            with self.assertRaisesRegex(RuntimeError, "prepare failed"):
                backup.run_job(self.job)
            rsync.assert_not_called()
        self.assertEqual([x.args[0] for x in hooks.call_args_list], ["pre-hook", "finally-hook"])

    def test_success_runs_post_then_finally(self):
        with patch.object(backup.subprocess, "run", side_effect=self.fake_rsync), patch.object(backup, "run_hook") as hooks:
            backup.run_job(self.job)
        self.assertEqual([x.args[0] for x in hooks.call_args_list], ["pre-hook", "post-hook", "finally-hook"])

    def test_finally_failure_does_not_replace_original_error(self):
        def hook(name, command):
            if name == "finally-hook":
                raise RuntimeError("restore failed")
        with patch.object(backup.subprocess, "run", side_effect=subprocess.CalledProcessError(23, ["rsync"])), patch.object(backup, "run_hook", side_effect=hook):
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                backup.run_job(self.job)
        self.assertIn("restore failed", raised.exception.__notes__[0])

    def test_mount_is_rechecked_before_snapshot_publication(self):
        old = self.create_old_snapshot("20260101-010101")
        with patch.object(backup.subprocess, "run", side_effect=self.fake_rsync), patch.object(backup, "validate_destination", side_effect=[None, None, None, RuntimeError("mount lost")]):
            with self.assertRaisesRegex(RuntimeError, "mount lost"):
                backup.run_job(self.job)
        self.assertEqual(snapshots.list_snapshots(self.job.destination), [old])

    def test_dry_run_all_or_scheduled_cannot_execute_backups(self):
        for flag in ("--all", "--scheduled"):
            with self.subTest(flag=flag), patch("sys.argv", ["bk-manager", "run", flag, "--dry-run"]), patch.object(cli, "ensure_state_dirs"), patch.object(cli, "acquire_lock") as lock:
                with self.assertRaises(SystemExit) as exc:
                    cli.main()
                self.assertEqual(exc.exception.code, 2)
                lock.assert_not_called()

    def test_retention_ignores_partial_other_dirs_and_links(self):
        old = self.create_old_snapshot("20260101-010101")
        current = self.create_old_snapshot("20260102-010101")
        unrelated = self.create_old_snapshot("archives")
        partial = self.create_old_snapshot(".partial-failed")
        invalid = self.create_old_snapshot("20261399-010101")
        symlink = self.destination / "20260103-010101"
        symlink.symlink_to(unrelated)
        snapshots.cleanup_old_snapshots(self.job.destination, 1)
        self.assertFalse(old.exists())
        for kept in (current, unrelated, partial, invalid, symlink):
            self.assertTrue(kept.exists())

    def test_publish_never_overwrites_existing_snapshot(self):
        existing = self.create_old_snapshot("20260101-010101")
        stage = snapshots.create_staging(self.job.destination)
        with self.assertRaises(FileExistsError):
            snapshots.publish_snapshot(stage, str(existing))
        self.assertTrue(Path(stage).is_dir())
        self.assertTrue(existing.is_dir())

    def test_dry_run_does_not_run_hooks_or_create_destination(self):
        group = Group("example", True, "", Schedule("daily", "03:00"), [self.job])
        with patch.object(backup, "run_hook") as hook, patch.object(backup.subprocess, "run") as rsync:
            backup.dry_run_group(group)
        hook.assert_not_called()
        cmd = rsync.call_args.args[0]
        self.assertIn("--dry-run", cmd)
        self.assertIn("--itemize-changes", cmd)
        self.assertFalse(self.destination.exists())

    def test_preserves_non_retention_destination(self):
        self.job.retention = None
        self.destination.mkdir()
        with patch.object(backup.subprocess, "run", side_effect=self.fake_rsync):
            backup.run_job(self.job)
        self.assertTrue((self.destination / "copied").is_file())

    def test_remote_lifecycle_via_local_shell(self):
        # Exercise the actual generated shell commands without an SSH server.
        remote = f"test:{self.destination} with spaces"
        def fake_ssh(host, command, capture=False):
            self.assertEqual(host, "test")
            return subprocess.run(
                ["sh", "-c", command], capture_output=capture, text=True, check=True
            )
        with patch.object(snapshots, "_ssh", side_effect=fake_ssh):
            self.assertEqual(snapshots.list_snapshots(remote), [])
            stage = snapshots.create_staging(remote)
            dest = remote + "/20260101-010101"
            snapshots.publish_snapshot(stage, dest)
            self.assertEqual(len(snapshots.list_snapshots(remote)), 1)
            stage = snapshots.create_staging(remote)
            snapshots.publish_snapshot(stage, remote + "/20260102-010101")
            snapshots.cleanup_old_snapshots(remote, 1)
            self.assertEqual([p.name for p in snapshots.list_snapshots(remote)], ["20260102-010101"])

    @unittest.skipUnless(shutil.which("rsync"), "requires real rsync")
    def test_real_rsync_sparse_hardlinks_and_dry_run(self):
        file = self.source / "sparse"
        with file.open("wb") as stream:
            stream.seek(32 * 1024 * 1024)
            stream.write(b"x")
        group = Group("example", True, "", Schedule("daily", "03:00"), [self.job])
        backup.dry_run_group(group)
        self.assertFalse(self.destination.exists())
        with patch.object(snapshots, "snapshot_name", side_effect=["20260101-010101", "20260102-010101"]):
            backup.run_job(self.job)
            backup.run_job(self.job)
        first, second = [p / "sparse" for p in snapshots.list_snapshots(self.job.destination)]
        self.assertEqual(first.stat().st_ino, second.stat().st_ino)
        self.assertLess(second.stat().st_blocks * 512, second.stat().st_size)


if __name__ == "__main__":
    unittest.main()
