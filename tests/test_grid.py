"""Deterministic fixed-column line and heatmap grid contracts."""
import json
from PIL import Image, ImageDraw
from digitizer_core.grid import extract_grid, write_grid
from digitizer_core.masks import sha256


def test_grid_does_not_bridge_missing_or_unauthorized_column(tmp_path):
    config = dict(
        kind='line', plot_bounds=[0, 0, 4, 4], image_sha256='s',
        axes={'x': {'anchors': [[0, 0], [4, 4]]}, 'y': {'anchors': [[0, 4], [4, 0]]}},
    )
    Image.new('RGB', (8, 8), 'white').save(tmp_path / 'overlay.png')
    rows = [dict(x_pixel=x, x=x, y=2, status='visible') for x in [0, 1, 3, 4]]
    rows[-1]['status'] = 'low_confidence'
    result = write_grid(rows, config, tmp_path, 5)
    assert result[2]['y'] is None and result[4]['y'] is None
    assert result[1]['y'] == 2


def test_extract_grid_keeps_masked_span_empty(tmp_path):
    image = Image.new('RGB', (200, 120), 'white'); d = ImageDraw.Draw(image)
    d.line([(20, 60), (180, 60)], fill='#2468b4', width=4)
    src = tmp_path / 'line.png'; image.save(src)
    config = dict(
        image='line.png', image_sha256=sha256(src), image_size=[200, 120],
        reviewed=True, review_note='Grid test fixture', kind='line', plot_bounds=[20, 10, 180, 110],
        exclusions=[dict(bounds=[90, 45, 110, 75], verified=True)],
        axes={'x': {'anchors': [[20, 0], [180, 160]]}, 'y': {'anchors': [[110, 0], [10, 100]]}},
        series=[dict(name='s', color='#2468b4')],
    )
    cfg = tmp_path / 'config.json'; cfg.write_text(json.dumps(config))
    report = extract_grid(cfg, tmp_path / 'out', columns=9)
    assert report['grid_rows'] == 9 and (tmp_path / 'out/grid.csv').exists()
    lines = (tmp_path / 'out/grid.csv').read_text().splitlines()
    # Middle column x=100 lies inside masked span [90, 110] and must have empty y.
    mid = lines[5].split(',')
    assert mid[1] == '4' and mid[5] == ''
