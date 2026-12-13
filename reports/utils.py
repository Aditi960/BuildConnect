import csv
from django.http import HttpResponse


def export_csv(filename, headers, rows):
    """
    Generate a downloadable CSV HttpResponse.
    """
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'

    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([
            "'" + value if isinstance(value, str) and (
                value.startswith(('\t', '\r', '\n')) or value.lstrip().startswith(('=', '+', '-', '@', '＝', '＋', '－', '＠'))
            ) else value
            for value in row
        ])

    return response
