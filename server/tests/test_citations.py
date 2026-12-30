import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models import Paper, Reference, Section
import citations


def make_paper():
    return Paper(
        id='citation-test', title='测试论文',
        sections=[Section(id='ch1', title='第一章', level=1,
                          draft='先引用[@b]，随后引用[@a]。')],
        references=[
            Reference(id='a', authors='甲', year=2024, title='甲文献'),
            Reference(id='b', authors='乙', year=2023, title='乙文献'),
        ],
    )


def test_sync_uses_first_appearance_order():
    paper = make_paper()
    result = citations.sync(paper)
    assert paper.sections[0].draft == '先引用[1]，随后引用[2]。'
    assert result['order'] == ['b', 'a']
    assert paper.references[1].citation_number == 1


def test_sync_reports_unknown_token():
    paper = make_paper()
    paper.sections[0].draft += ' 缺失[@missing]。'
    result = citations.sync(paper)
    assert result['missing_tokens'] == ['missing']
    assert '[@missing]' in paper.sections[0].draft


def test_sync_reports_old_numeric_citations_for_manual_review():
    paper = make_paper()
    paper.sections[0].draft = '已有引用[1]。'
    result = citations.sync(paper)
    assert result['numeric_citations'] == 1
    assert result['warning']


def test_reference_format_is_readable():
    ref = Reference(authors='张三', year=2024, title='研究题目', source='某期刊', doi='10.1/x')
    assert ref.formatted() == '张三. 研究题目. 某期刊. 2024. DOI:10.1/x'
