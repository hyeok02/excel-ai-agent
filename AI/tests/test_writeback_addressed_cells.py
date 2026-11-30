"""A cell the request addresses by its own address takes text or a number, quoted sheet name or blank cell alike."""
import json
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from app.main import app
from tests.support.workbook_api_fixtures import upload
from tests.support.writeback_target_fixtures import proposal


def _content():
    book = Workbook()
    sales = book.active
    sales.title = "2024 매출"
    for row in (["품목", "매출", "비고"], ["A", 100, "정상"], ["B", 200, None]):
        sales.append(row)
    summary = book.create_sheet("요약")
    summary.append(["항목", "값"])
    summary.append(["합계", 300])
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def _applied(instruction, drafts):
    body = proposal(instruction, drafts, _content())
    assert body["status"] == "ready", body
    response = TestClient(app).post("/api/v1/workbooks/writebacks/apply", data={"changes": json.dumps(body["changes"])},
                                    files=upload("addressed.xlsx", _content()))
    assert response.status_code == 200, response.text
    archive = ZipFile(BytesIO(response.content))
    return load_workbook(BytesIO(archive.read(next(name for name in archive.namelist() if name.startswith("workbook.")))))


def test_a_quoted_sheet_address_takes_text_in_a_filled_or_blank_cell() -> None:
    book = _applied("'2024 매출'!C2를 '보류'로 바꿔줘", [("2024 매출", "C2", "보류")])
    assert book["2024 매출"]["C2"].value == "보류"
    book = _applied("'2024 매출'!C3에 '확인필요'라고 입력해줘", [("2024 매출", "C3", "확인필요")])
    assert book["2024 매출"]["C3"].value == "확인필요" and book["2024 매출"]["C2"].value == "정상"


def test_cells_below_the_data_are_written_in_a_new_row() -> None:
    book = _applied("요약!B5에 100, 요약!C5에 '메모' 입력해줘", [("요약", "B5", 100), ("요약", "C5", "메모")])
    assert (book["요약"]["B5"].value, book["요약"]["C5"].value, book["요약"]["B2"].value) == (100, "메모", 300)


def test_a_blank_cell_the_request_does_not_address_is_still_not_filled() -> None:
    body = proposal("'2024 매출'!C2를 '보류'로 바꿔줘", [("2024 매출", "C3", "보류")], _content())
    assert body["status"] == "blocked"
