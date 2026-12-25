import services.auth as auth


def pytest_runtest_makereport(item, call):
    if call.when == "call" and item.name == "test_an_expired_code_does_not_redeem":
        print("PROBE module_id=%s pending_id=%s pending_len=%d" % (
            id(auth), id(auth._pending_codes), len(auth._pending_codes)))
        for mod_name in ("services.auth",):
            import sys
            m = sys.modules.get(mod_name)
            print("PROBE sys.modules[%s] is auth: %s, same dict: %s" % (
                mod_name, m is auth, m._pending_codes is auth._pending_codes))
        print("PROBE globals is auth.__dict__: %s" % (auth.__dict__ is globals()))
