"""Read small XLSX workbooks without executing workbook content or macros."""
import base64
import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET

NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
MAX_UNCOMPRESSED = 5_000_000


def xlsx_to_csv(encoded):
    try:
        data = base64.b64decode(encoded, validate=True)
        if len(data) > 2_000_000:
            raise ValueError('Spreadsheet exceeds 2 MB.')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNCOMPRESSED:
                raise ValueError('Spreadsheet contents exceed the size limit.')
            names = set(archive.namelist())
            # Deliberately use the first worksheet: the UI explains the contract.
            sheets = sorted((n for n in names if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', n)), key=lambda x: int(re.search(r'sheet(\d+)', x).group(1)))
            if not sheets:
                raise ValueError('No worksheet found.')
            strings = []
            if 'xl/sharedStrings.xml' in names:
                shared = ET.fromstring(archive.read('xl/sharedStrings.xml'))
                strings = [''.join(t.text or '' for t in item.findall('.//s:t', NS)) for item in shared.findall('s:si', NS)]
            root = ET.fromstring(archive.read(sheets[0]))
            output = io.StringIO(newline='')
            writer = csv.writer(output)
            for row in root.findall('.//s:sheetData/s:row', NS):
                values = []
                for cell in row.findall('s:c', NS):
                    if cell.find('s:f', NS) is not None:
                        raise ValueError('Formula cells are not supported; export values instead.')
                    ref = cell.get('r', '')
                    match = re.match(r'([A-Z]+)', ref)
                    if not match:
                        raise ValueError('Invalid cell reference.')
                    index = 0
                    for char in match.group(1): index = index * 26 + ord(char) - 64
                    if index > 100:
                        raise ValueError('Too many spreadsheet columns.')
                    while len(values) < index: values.append('')
                    kind = cell.get('t')
                    value = cell.findtext('s:v', default='', namespaces=NS)
                    if kind == 's': value = strings[int(value)]
                    elif kind == 'inlineStr': value = ''.join(t.text or '' for t in cell.findall('.//s:t', NS))
                    elif kind not in (None, 'n', 'str'): raise ValueError('Unsupported cell type.')
                    values[index - 1] = value
                writer.writerow(values)
            return output.getvalue()
    except (ValueError, IndexError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        raise ValueError('Invalid XLSX: ' + str(exc)) from exc
