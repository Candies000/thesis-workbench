import reference_import


def test_parse_gbt7714_batch():
    text = '[1] 张三, 李四. 一个题目[J]. 管理学刊, 2024, 37(2): 12-19. DOI:10.1234/test.\n'
    items = reference_import.parse_text(text)
    assert len(items) == 1
    assert items[0]['year'] == 2024
    assert items[0]['volume'] == '37'
    assert items[0]['issue'] == '2'
    assert items[0]['pages'] == '12-19'
    assert items[0]['doi'] == '10.1234/test'


def test_parse_ris_and_bibtex():
    ris = 'TY  - JOUR\nAU  - 张三\nTI  - 测试题名\nJO  - 测试期刊\nPY  - 2024\nER  -\n'
    bib = '@article{x, author={Zhang San}, title={Test}, journal={Journal}, year={2024}}'
    assert reference_import.parse_text(ris)[0]['title'] == '测试题名'
    assert reference_import.parse_text(bib)[0]['source'] == 'Journal'
