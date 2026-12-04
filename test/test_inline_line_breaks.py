"""
<hp:t> 안의 줄바꿈·탭 뒤 텍스트가 보존되는지 확인하는 회귀 테스트

한컴오피스는 문단 안 줄바꿈(Shift+Enter)을 <hp:t>첫 줄<hp:lineBreak/>둘째 줄</hp:t>
형태로 저장합니다. 둘째 줄은 lineBreak 요소의 tail입니다.
"""

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from airun_hwp.reader.hwpx_reader_ordered import HWPXReaderOrdered

NS = (
    'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
    'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"'
)


def _para(inner: str) -> str:
    return f'<hp:p id="0" paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">{inner}</hp:run></hp:p>'


def _write_hwpx(path: Path, body: str) -> Path:
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('mimetype', 'application/hwp+zip')
        zf.writestr('Contents/header.xml', '<hh:head xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head"/>')
        zf.writestr('Contents/content.hpf', '<opf:package xmlns:opf="http://www.idpf.org/2007/opf/"/>')
        zf.writestr('Contents/section0.xml', f'<?xml version="1.0" encoding="UTF-8"?><hs:sec {NS}>{body}</hs:sec>')
    return path


def _markdown(path: Path) -> str:
    document = HWPXReaderOrdered().parse(str(path))
    return document.to_markdown_ordered(include_metadata=False)


class TestInlineLineBreaks:
    def test_text_after_line_breaks_is_kept(self, tmp_path):
        path = _write_hwpx(
            tmp_path / 'linebreak.hwpx',
            _para('<hp:t>붙임 1. 개요<hp:lineBreak/>2. 사진<hp:lineBreak/>3. 일정</hp:t>'),
        )
        markdown = _markdown(path)
        assert '2. 사진' in markdown
        assert '3. 일정' in markdown

    def test_text_after_tab_is_kept(self, tmp_path):
        path = _write_hwpx(tmp_path / 'tab.hwpx', _para('<hp:t>평균<hp:tab/>39.6℃</hp:t>'))
        assert '평균 39.6℃' in _markdown(path)

    def test_text_after_unknown_inline_element_is_kept(self, tmp_path):
        path = _write_hwpx(
            tmp_path / 'marker.hwpx',
            _para('<hp:t>앞<hp:markpenBegin/>형광펜<hp:markpenEnd/>뒤</hp:t>'),
        )
        assert '앞형광펜뒤' in _markdown(path)

    def test_text_after_line_break_in_table_cell_is_kept(self, tmp_path):
        cell_para = _para('<hp:t>담당자 홍길동<hp:lineBreak/>044-000-0000</hp:t>')
        table = (
            '<hp:tbl rowCnt="1" colCnt="1"><hp:tr><hp:tc>'
            '<hp:cellAddr colAddr="0" rowAddr="0"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
            f'<hp:subList>{cell_para}</hp:subList></hp:tc></hp:tr></hp:tbl>'
        )
        path = _write_hwpx(tmp_path / 'cell.hwpx', _para(table))
        markdown = _markdown(path)
        # 줄바꿈은 공백이 되어 Markdown 표의 한 행 안에 남아야 한다
        assert '| 담당자 홍길동 044-000-0000 |' in markdown
