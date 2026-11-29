"""Deterministic grids measured from original pixels, never drawn by a model."""
import csv
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from .engine import run, save_json, axes
from .masks import read_config, sha256


def write_grid(records, config, out, columns=49):
    """Fixed x-grid, nearest source column only; missing columns stay missing."""
    if config['kind'] != 'line' or not 2 <= columns <= 5001:
        raise ValueError('Fixed x grid needs a line chart and 2–5001 columns.')
    xa, ya = axes(config); l, t, r, b = config['plot_bounds']
    lookup = {int(p['x_pixel']): p for p in records}
    rows = []
    for i, xp in enumerate(np.linspace(l, r, columns)):
        nearest = int(np.floor(xp + .5)); p = lookup.get(nearest, {})
        if p.get('status') in {'low_confidence', 'candidate_not_authorized'}:
            p = {**p, 'y': None}
        # Grid coordinate and measured source column are both retained.
        rows.append(dict(
            grid_column=i, grid_x=float(xa.value_at_pixel(xp)), sample_x_pixel=nearest,
            x=p.get('x', float(xa.value_at_pixel(nearest))), y=p.get('y'), status=p.get('status', 'missing'),
            data_type='digitized_approximation', source_sha256=config['image_sha256'],
            extraction_error=p.get('extraction_error') if p.get('y') is not None else None, x_error=p.get('x_error'),
            source_file=p.get('source_file', ''), source_doi=config.get('source_doi', ''),
            figure_or_table=config.get('figure', ''), unit=config.get('unit', ''),
        ))
    with (out / 'grid.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    im = Image.open(out / 'overlay.png').convert('RGB'); draw = ImageDraw.Draw(im)
    for xp in np.linspace(l, r, columns):
        draw.line([(xp, t), (xp, b)], fill='#b8cbc5', width=1)
    for p in rows:
        if p['y'] is not None:
            xp = p['sample_x_pixel']; yp = float(ya.pixel_at_value(p['y']))
            draw.ellipse((xp - 4, yp - 4, xp + 4, yp + 4), fill='#e43a57')
    im.save(out / 'grid-overlay.png')
    return rows


def extract_grid(config_path, out, columns=49):
    config, _ = read_config(config_path); out = Path(out)
    if config['kind'] not in {'line', 'heatmap'}:
        raise ValueError('Grid extraction supports fixed-x line sampling and heatmap cells.')
    records, report = run(config_path, out)
    if config['kind'] == 'line':
        # One independent grid for each target series, with identical source columns.
        combined = []
        for series in config['series']:
            rows = write_grid([p for p in records if p['series'] == series['name']], config, out, columns)
            combined.extend(dict(series=series['name'], **r) for r in rows)
        with (out / 'grid.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(combined[0])); writer.writeheader(); writer.writerows(combined)
        # Overlay every series, not merely the last grid written in the loop.
        image = Image.open(out / 'grid-overlay.png').convert('RGB'); draw = ImageDraw.Draw(image); _, ya = axes(config)
        for row in combined:
            if row['y'] is not None:
                x = row['sample_x_pixel']; y = ya.pixel_at_value(row['y'])
                draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill='#e43a57')
        image.save(out / 'grid-overlay.png')
        count = len(combined)
    else:
        rows = []; image = Image.open(out / 'original.png').convert('RGB'); draw = ImageDraw.Draw(image)
        cells = report['details']['heatmap']['cells']
        for rec, cell in zip(records, cells):
            bounds = cell['cell_bounds_pixel']; draw.rectangle(bounds, outline='#193d39', width=1)
            rows.append(dict(
                row=cell['row_index'], column=cell['column_index'], row_label=cell['row_label'], column_label=cell['column_label'],
                value=rec['y'], status=rec['status'], value_status=rec['value_status'], interval_low=rec['interval_low'], interval_high=rec['interval_high'],
                data_type='digitized_approximation', source_sha256=config['image_sha256'],
                source_file=rec['source_file'], source_doi=config.get('source_doi', ''), figure_or_table=config.get('figure', ''), unit=config.get('unit', ''),
                extraction_error=rec['extraction_error'], x_pixel=rec['x_pixel'], y_pixel=rec['y_pixel'],
            ))
        with (out / 'grid.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
        image.save(out / 'grid-overlay.png'); count = len(rows)
    grid_report = dict(
        grid_rows=count, kind=config['kind'], source_sha256=config['image_sha256'], grid_sha256=sha256(out / 'grid.csv'),
        note='Line samples use nearest source column without interpolation. Heatmap values use original calibrated colours; saturated endpoints are intervals.',
    )
    save_json(out / 'grid-report.json', grid_report)
    return grid_report
