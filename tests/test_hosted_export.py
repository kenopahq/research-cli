"""Read the generated OOXML independently of the hosted workbook writer."""

import unittest
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from research_cli.hosted.export import public_workbook
from research_cli.providers import tgstat
from tests.fixtures import TGSTAT_LINK, TGSTAT_POST_HTML, TGSTAT_TEXT


SHEET = "xl/worksheets/sheet1.xml"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def worksheet(hits):
    with ZipFile(BytesIO(public_workbook(hits))) as package:
        return ET.fromstring(package.read(SHEET))


def cells(sheet, row):
    result = {}
    for cell in sheet.find(f"{NS}sheetData/{NS}row[@r='{row}']"):
        value = cell.findtext(f"{NS}is/{NS}t") if cell.get("t") == "inlineStr" else cell.findtext(f"{NS}v")
        result[cell.get("r")] = value
    return result


class PublicWorkbookTests(unittest.TestCase):
    def setUp(self):
        self.hit, = tgstat.parse_posts(TGSTAT_POST_HTML)

    def test_deterministic_data_only_package(self):
        book = public_workbook([self.hit])
        self.assertIsInstance(book, bytes)
        self.assertEqual(book, public_workbook([self.hit]))
        with ZipFile(BytesIO(book)) as package:
            self.assertIsNone(package.testzip())
            self.assertCountEqual(package.namelist(), [
                "[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
                "xl/_rels/workbook.xml.rels", SHEET,
            ])
            for part in package.infolist():
                self.assertEqual(part.date_time, (1980, 1, 1, 0, 0, 0))
                root = ET.fromstring(package.read(part))
                if part.filename.endswith(".rels"):
                    expected = "xl/workbook.xml" if part.filename == "_rels/.rels" else "worksheets/sheet1.xml"
                    self.assertEqual([rel.get("Target") for rel in root], [expected])
                    self.assertNotIn("TargetMode", root[0].attrib)
                self.assertIsNone(root.find(f".//{NS}f"))
                self.assertIsNone(root.find(f".//{NS}hyperlink"))
            self.assertNotIn(b"macroEnabled", package.read("[Content_Types].xml"))

    def test_fixture_columns_and_only_public_fields(self):
        hit = dict(self.hit, image="not-for-export", forwarded_from="not-for-export")
        sheet = worksheet([hit])
        self.assertNotIn(b"not-for-export", ET.tostring(sheet))
        self.assertEqual(list(cells(sheet, 1).values()), [
            "Published", "Channel", "Username", "URL", "Text", "Views", "Quotes", "Shares",
        ])
        self.assertEqual(cells(sheet, 2), {
            "A2": "31 Aug, 03:49", "B2": "fixturechan", "C2": "fixturechan",
            "D2": TGSTAT_LINK, "E2": TGSTAT_TEXT, "F2": "42", "G2": "3", "H2": "1",
        })
        self.assertEqual(sheet.find(f".//{NS}c[@r='D2']").get("t"), "inlineStr")
        self.assertEqual(sheet.find(f".//{NS}c[@r='F2']/{NS}v").text, "42")
        widths = [float(col.get("width")) for col in sheet.find(f"{NS}cols")]
        self.assertEqual(len(widths), 8)
        self.assertGreater(widths[4], widths[5])

    def test_formula_like_text_and_xml_are_literal(self):
        text = '=HYPERLINK("https://example.org")</t><f>1</f> & "月" 😃\n\t\r '
        sheet = worksheet([dict(self.hit, published="+1", title="@SUM(A1)", text=text),
                           dict(self.hit, text="-2+3")])
        for ref, expected in (("A2", "+1"), ("B2", "@SUM(A1)"), ("E2", text), ("E3", "-2+3")):
            cell = sheet.find(f".//{NS}c[@r='{ref}']")
            self.assertEqual(cell.get("t"), "inlineStr")
            self.assertEqual(cell.findtext(f"{NS}is/{NS}t"), expected)
        self.assertIsNone(sheet.find(f".//{NS}f"))
        self.assertIsNone(sheet.find(f".//{NS}hyperlink"))
        literal = worksheet([dict(self.hit, text="_x000A_")])
        self.assertEqual(cells(literal, 2)["E2"], "_x005F_x000A_")

    def test_optional_cells_do_not_shift_or_invent_counts(self):
        hit = dict(self.hit, quotes=0)
        for key in ("published", "title", "text", "views", "shares"):
            del hit[key]
        self.assertEqual(cells(worksheet([hit]), 2), {"C2": "fixturechan", "D2": TGSTAT_LINK, "G2": "0"})

    def test_reject_entire_batch_if_visibility_or_identity_is_unclear(self):
        private = TGSTAT_POST_HTML.replace("fixturechan/12", "joinchat/abcdefgh1234/12")
        deleted = TGSTAT_POST_HTML.replace("post-container", "post-container deleted")
        for html in (private, deleted):
            with self.assertRaises(ValueError):
                public_workbook([self.hit, *tgstat.parse_posts(html)])
        for key in ("username", "message_id", "link", "url", "telegram"):
            with self.subTest(missing=key), self.assertRaises(ValueError):
                public_workbook([{k: v for k, v in self.hit.items() if k != key}])
        tg = self.hit["telegram"]
        for changed in (
            {"username": "other"}, {"message_id": 42}, {"message_id": 12.0},
            {"private": True}, {"private": 0}, {"public": False}, {"invite": ""},
            {"internal": True}, {"deleted": "false"}, {"link": "https://t.me/c/23/12"},
            {"telegram": []}, {"telegram": {"target": TGSTAT_LINK}}, {"telegram": {"private": False}},
            {"telegram": dict(tg, target="https://t.me/fixturechan/13")},
            {"telegram": dict(tg, username="other")}, {"telegram": dict(tg, message_id=13)},
            {"telegram": dict(tg, link="https://t.me/c/11/12")},
            {"telegram": dict(tg, private=True)}, {"telegram": dict(tg, private=0)},
            {"telegram": dict(tg, invite="abcdefgh")}, {"telegram": dict(tg, deleted=True)},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                public_workbook([dict(self.hit, **changed)])

    def test_reject_noncanonical_or_reserved_links_even_if_targets_agree(self):
        for name, message_id, url in [
            ("fixturechan", 12, TGSTAT_LINK + suffix) for suffix in ("/", "\n", "?single", "#x", "/3")
        ] + [
            (name, 12, f"https://t.me/{name}/12") for name in (
                "c", "s", "c/22", "joinCHAT", "+abcdefgh", "share", "login", "123456", "a" * 33,
                "@fixturechan", "bad name", "bädname", "foo.bar", "_fixturechan",
            )
        ] + [
            ("fixturechan", 12, "http://t.me/fixturechan/12"),
            ("fixturechan", 12, "https://t.me/fixturechan/012"),
            ("fixturechan", 0, "https://t.me/fixturechan/0"),
            ("fixturechan", 2**31, "https://t.me/fixturechan/2147483648"),
        ]:
            hit = dict(self.hit, username=name, message_id=message_id, url=url, link=url,
                       telegram=dict(self.hit["telegram"], target=url))
            with self.subTest(url=url), self.assertRaises(ValueError):
                public_workbook([hit])

    def test_type_and_cell_limits(self):
        for bad in (None, {}, [None], ["post"], (self.hit,)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                public_workbook(bad)
        for field, value in (
            ("title", []), ("text", None), ("published", 123), ("views", -1),
            ("views", True), ("quotes", "22"), ("shares", 1.5), ("shares", 10**15),
            ("text", "\x00"), ("text", "\ufffe"), ("text", "\ud800"),
            ("text", "x" * 32768), ("title", "😃" * 16384), ("text", "\n" * 254),
        ):
            with self.subTest(field=field, value=repr(value)[:20]), self.assertRaises(ValueError):
                public_workbook([dict(self.hit, **{field: value})])
        longest = "😃" * 16383 + "!"
        self.assertEqual(cells(worksheet([dict(self.hit, text=longest)]), 2)["E2"], longest)

    def test_row_and_uncompressed_xml_limits(self):
        self.assertEqual(len(worksheet([]).find(f"{NS}sheetData")), 1)
        self.assertEqual(len(worksheet([self.hit] * 1000).find(f"{NS}sheetData")), 1001)
        with self.assertRaises(ValueError):
            public_workbook([self.hit] * 1001)
        # 6 MB of input expands to over 25 MiB of XML despite excellent compression.
        with self.assertRaises(ValueError):
            public_workbook([dict(self.hit, text="&" * 30000)] * 200)
