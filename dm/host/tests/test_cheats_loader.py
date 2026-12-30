import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "loader.c"

class CheatLoaderLifecycle(unittest.TestCase):
    def setUp(self):
        self.s = SRC.read_text()

    def test_nro_load_notifies_after_unlock(self):
        body = self.s[self.s.index("void nro_load(module_t *m)"):self.s.index("// A JIT plugin", self.s.index("void nro_load(module_t *m)"))]
        call = body.index("dm_cheats_module_ready(m);")
        unlock = body.index("pthread_rwlock_unlock(&g_modules_mu);")
        self.assertGreater(call, unlock)
        self.assertIn("nro_reset_data(m); g_loaded[g_nloaded++] = m;", body)

    def test_alone_load_and_unloads_notify(self):
        start = self.s.index("void nro_load_alone(module_t *m)")
        end = self.s.index("// Its fini has run", start)
        body = self.s[start:end]
        self.assertEqual(body.count("dm_cheats_module_ready(m);"), 1)
        self.assertIn("m->alone = 1", body)
        self.assertGreater(body.index("dm_cheats_module_ready(m);"), body.index("pthread_rwlock_unlock(&g_modules_mu);"))
        unload = self.s[self.s.index("void nro_unload_alone"):self.s.index("void nro_unload(module_t *m)")]
        self.assertEqual(unload.count("dm_cheats_module_ready(m);"), 1)
        self.assertGreater(unload.index("dm_cheats_module_ready(m);"), unload.index("pthread_rwlock_unlock(&g_modules_mu);"))

    def test_mac_binds_manifest_but_ios_does_not_rebind(self):
        main = (SRC.parent / "main.c").read_text()
        mac = main.split("#if !TARGET_OS_IPHONE", 1)[1].split("#endif", 1)[0]
        self.assertIn('getenv("DM_FEATURE_ROOT")', mac)
        self.assertIn("dm_cheats_bind_program(feature_root && *feature_root ? feature_root : argv[1], false)", mac)
        self.assertEqual(main.count('dm_cheats_bind_program('), 1)

    def test_linked_unload_clears_before_unload_notification(self):
        start = self.s.index("void nro_unload(module_t *m)")
        end = self.s.index("// ---- A served", start)
        body = self.s[start:end]
        self.assertEqual(body.count("dm_cheats_module_ready(m);"), 1)
        self.assertGreater(body.index("dm_cheats_module_ready(m);"), body.index("pthread_rwlock_unlock(&g_modules_mu);"))

if __name__ == "__main__":
    unittest.main()
