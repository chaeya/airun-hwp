"""
병합 셀이 있는 표가 격자 위치대로 변환되는지 확인하는 회귀 테스트

OWPML은 셀 위치와 병합 크기를 <hp:tc>의 속성이 아니라
<hp:cellAddr colAddr rowAddr>, <hp:cellSpan colSpan rowSpan> 하위 요소에 둡니다.
"""

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from airun_hwp.models.content import Table, TableCell
from airun_hwp.reader.hwpx_reader_ordered import HWPXReaderOrdered

NS = (
    'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
    'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"'
)


def _para(inner: str) -> str:
    return f'<hp:p id="0" paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">{inner}</hp:run></hp:p>'


def _cell(row: int, col: int, text: str, rowspan: int = 1, colspan: int = 1) -> str:
    return (
        f'<hp:tc><hp:cellAddr colAddr="{col}" rowAddr="{row}"/>'
        f'<hp:cellSpan colSpan="{colspan}" rowSpan="{rowspan}"/>'
        f'<hp:subList>{_para(f"<hp:t>{text}</hp:t>")}</hp:subList></hp:tc>'
    )


def _table(rows: int, cols: int, tr_cells) -> str:
    trs = ''.join(f'<hp:tr>{"".join(cells)}</hp:tr>' for cells in tr_cells)
    return _para(f'<hp:tbl rowCnt="{rows}" colCnt="{cols}">{trs}</hp:tbl>')


def _parse_tables(tmp_path: Path, body: str):
    path = tmp_path / 'table.hwpx'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('mimetype', 'application/hwp+zip')
        zf.writestr('Contents/header.xml', '<hh:head xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head"/>')
        zf.writestr('Contents/content.hpf', '<opf:package xmlns:opf="http://www.idpf.org/2007/opf/"/>')
        zf.writestr('Contents/section0.xml', f'<?xml version="1.0" encoding="UTF-8"?><hs:sec {NS}>{body}</hs:sec>')
    document = HWPXReaderOrdered().parse(str(path))
    tables = [t.content for s in document.sections for t in s.tokens if t.type == 'table']
    return document, tables


class TestTableCellSpans:
    def test_two_level_header_keeps_columns_aligned(self, tmp_path):
        # | 구분 | 2025년 (2칸) | 2026년 (2칸) |
        # |      | 상반기 | 하반기 | 상반기 | 하반기 |
        # | 서울 | 80 | 92 | 52 | 12 |
        body = _table(3, 5, [
            [_cell(0, 0, '구분', rowspan=2), _cell(0, 1, '2025년', colspan=2), _cell(0, 3, '2026년', colspan=2)],
            [_cell(1, 1, '상반기'), _cell(1, 2, '하반기'), _cell(1, 3, '상반기'), _cell(1, 4, '하반기')],
            [_cell(2, 0, '서울'), _cell(2, 1, '80'), _cell(2, 2, '92'), _cell(2, 3, '52'), _cell(2, 4, '12')],
        ])
        document, tables = _parse_tables(tmp_path, body)
        assert tables[0].get_grid() == [
            ['구분', '2025년', '', '2026년', ''],
            ['', '상반기', '하반기', '상반기', '하반기'],
            ['서울', '80', '92', '52', '12'],
        ]
        markdown = document.to_markdown_ordered(include_metadata=False)
        assert '| 구분 | 2025년 |  | 2026년 |  |' in markdown

    def test_row_spanning_category_column(self, tmp_path):
        body = _table(3, 2, [
            [_cell(0, 0, '디지털', rowspan=2), _cell(0, 1, 'AI 바우처')],
            [_cell(1, 1, '데이터 댐')],
            [_cell(2, 0, '복지'), _cell(2, 1, '돌봄 지원')],
        ])
        _, tables = _parse_tables(tmp_path, body)
        assert tables[0].get_grid() == [
            ['디지털', 'AI 바우처'],
            ['', '데이터 댐'],
            ['복지', '돌봄 지원'],
        ]

    def test_nested_table_cells_are_not_mixed_into_outer_row(self, tmp_path):
        inner = (
            '<hp:tbl rowCnt="1" colCnt="2"><hp:tr>'
            + _cell(0, 0, '안1') + _cell(0, 1, '안2')
            + '</hp:tr></hp:tbl>'
        )
        outer_cell = (
            '<hp:tc><hp:cellAddr colAddr="1" rowAddr="0"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
            f'<hp:subList>{_para(inner)}</hp:subList></hp:tc>'
        )
        body = _para(
            '<hp:tbl rowCnt="1" colCnt="2"><hp:tr>' + _cell(0, 0, '바깥') + outer_cell + '</hp:tr></hp:tbl>'
        )
        _, tables = _parse_tables(tmp_path, body)
        assert len(tables[0].get_grid()[0]) == 2


class TestTableGetGrid:
    def test_table_without_spans_matches_get_data(self):
        table = Table()
        table.add_row(['a', 'b'])
        table.add_row(['c', 'd'])
        assert table.get_grid() == table.get_data() == [['a', 'b'], ['c', 'd']]

    def test_spans_are_expanded_by_position(self):
        table = Table()
        table.add_row([TableCell(text='병합', row=0, col=0, colspan=2), TableCell(text='x', row=0, col=2)])
        table.add_row([TableCell(text='1', row=1, col=0), TableCell(text='2', row=1, col=1), TableCell(text='3', row=1, col=2)])
        assert table.get_grid() == [['병합', '', 'x'], ['1', '2', '3']]
        assert table.get_data() == [['병합', 'x'], ['1', '2', '3']]  # 기존 동작 유지
