from ci.web_wizard import create_app


def test_index_contains_complete_wizard_contract(tmp_path):
    client = create_app(tmp_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    for stage in ("Domains", "Themes", "Review", "Run", "Results"):
        assert f'data-step-label="{stage}"' in html
    for control in (
        'id="domains"',
        'name="mode"',
        'id="max-pages"',
        'id="crawl-delay"',
        'id="focus-domain"',
        'id="theme-list"',
    ):
        assert control in html
    assert 'aria-live="polite"' in html
    assert 'id="saturation-preview"' in html
    assert 'id="timeline-preview"' in html
    assert 'wizard.css' in html
    assert 'wizard.js' in html
