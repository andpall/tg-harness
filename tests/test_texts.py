from tg_harness import texts


def test_every_language_has_the_same_keys():
    for table in (texts.TEXTS, texts.BUTTONS, texts.SETTINGS_MENU, texts.COMMAND_MENU):
        assert set(table) == set(texts.LANGUAGES)
    for table in (texts.TEXTS, texts.COMMAND_MENU):
        keys = [set(table[language]) for language in texts.LANGUAGES]
        assert all(language_keys == keys[0] for language_keys in keys)


def test_buttons_map_to_the_same_commands_in_every_language():
    for table in (texts.BUTTONS, texts.SETTINGS_MENU):
        commands = [list(table[language].values()) for language in texts.LANGUAGES]
        assert all(language_commands == commands[0] for language_commands in commands)
