import base64
import io
import unittest
import zipfile
from spreadsheet import xlsx_to_csv

class SpreadsheetTests(unittest.TestCase):
    def workbook(self, cell):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w') as z:
            z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">'+cell+'</row></sheetData></worksheet>')
        return base64.b64encode(out.getvalue()).decode()
    def test_inline_cells(self):
        self.assertEqual(xlsx_to_csv(self.workbook('<c r="A1" t="inlineStr"><is><t>id</t></is></c><c r="B1" t="inlineStr"><is><t>name</t></is></c>')), 'id,name\r\n')
    def test_formula_rejected(self):
        with self.assertRaises(ValueError): xlsx_to_csv(self.workbook('<c r="A1"><f>1+1</f><v>2</v></c>'))

if __name__ == '__main__': unittest.main()
