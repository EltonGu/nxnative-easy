// A previous launcher seeded TXT only. A sidecar supplied by the player makes that
// same TXT an import; a later replacement must not shadow the bundled switch.
static void test_mac_import(const char *bundle, const char *hp, uint8_t *page) {
    // The surrounding selector fixture temporarily replaces main; mirror its writable mapping too.
    uint8_t *saved_alias = g_alias;
    g_alias = page;
    const char *txt = "[Coins]\n04000000 00004090 00000064\n";
    const char *custom = "name\tkind\tsection\nCoins\tdata\tPersonal\n";
    const char *edited = "[Coins]\n04000000 00004090 0000002A\n";
    char hash[65], files[160], features[2000];
    hash_text(txt, hash);
    snprintf(files, sizeof files, "\"cheats/1111111111111111.txt\":\"%s\"", hash);
    snprintf(features, sizeof features,
             "{\"id\":\"coins\",\"label\":\"Coins\",\"category\":\"Reviewed\",\"backend\":\"data_vm\","
             "\"bindings\":[{\"module\":\"main\",\"build_id\":\"%s\"}],\"ordinal\":0,\"name_ordinal\":0,"
             "\"source_sha256\":\"%s\",\"meta_sha256\":null,\"payload\":{\"resource\":\"cheats/1111111111111111.txt\","
             "\"sha256\":\"%s\",\"meta_sha256\":null,\"records\":[\"txt:0\"]}},%s", dm_main_build(), hash, hash, hp);
    put("bundle/cheats/1111111111111111.txt", txt);
    put("1111111111111111.txt", txt);
    catalog("mac", files, features, NULL);
    CHECK(dm_cheats_bind_program(bundle, false), "Mac: bind bundled data and switch");
    load_all();
    CHECK(dm_cheats_ncheats() == 2 && !strcmp(dm_cheat_section_at(panel(at("Coins", 0))), "Reviewed") &&
          at("Coins", 1) < 0 && at("HP", 1) < 0, "Mac: identical legacy TXT uses one reviewed row");
    on_and_pass(panel(at("HP", 0)));
    on_and_pass(panel(at("Coins", 0)));
    CHECK(page[0x10000] && page[0x4090] == 100, "Mac: bundled effect and switch both execute");
    put("1111111111111111.meta.tsv", custom);
    dm_cheats_reload();
    CHECK(dm_cheats_ncheats() == 2 && !strcmp(dm_cheat_section_at(panel(at("Coins", 0))), "Personal") &&
          page[0x10000], "Mac: custom metadata alone selects the import alongside one active switch");
    page[0x4090] = 0;
    on_and_pass(panel(at("Coins", 0)));
    CHECK(page[0x4090] == 100, "Mac: custom metadata retains the matching TXT effect");
    put("1111111111111111.txt", edited);
    rm("1111111111111111.meta.tsv");
    dm_cheats_reload();
    on_and_pass(panel(at("Coins", 0)));
    CHECK(dm_cheats_ncheats() == 2 && page[0x4090] == 42 && page[0x10000] &&
          at("Coins", 1) < 0 && at("HP", 1) < 0, "Mac: modified TXT replaces bundled data without duplicating rows");
    CHECK(!strcmp(get("1111111111111111.txt"), edited) && !strcmp(get("bundle/cheats/1111111111111111.txt"), txt),
          "Mac: reload preserves imported and bundled definitions");
    dm_cheat_toggle(panel(at("HP", 0)));
    CHECK(!page[0x10000], "Mac: bundled switch remains independently toggleable with imported data");
    rm("1111111111111111.txt");
    rm("1111111111111111.enabled");
    g_alias = saved_alias;
}
