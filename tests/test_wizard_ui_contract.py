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
    assert 'id="output-list"' in html
    assert 'id="ai-status"' in html
    assert 'spyscraper-mark.svg' in html
    assert 'wizard.css' in html
    assert 'wizard.js' in html


def test_styles_use_local_brand_system(tmp_path):
    client = create_app(tmp_path).test_client()
    css = client.get("/static/wizard.css").get_data(as_text=True)

    assert "Overpass" in css
    assert "Verdana" in css
    assert "overpass-latin.woff2" in css
    assert "#315fc3" in css


def test_index_contains_first_launch_setup_and_key_rotation_controls(tmp_path):
    client = create_app(tmp_path).test_client()
    html = client.get("/").get_data(as_text=True)

    for control in (
        'id="setup-view"',
        'id="workflow-view"',
        'id="setup-form"',
        'id="openai-api-key"',
        'type="password"',
        'autocomplete="off"',
        'id="setup-status"',
        'role="status"',
        'id="rotate-key"',
    ):
        assert control in html


def test_wizard_setup_contract_gates_workflow_without_retaining_a_secret(tmp_path):
    client = create_app(tmp_path).test_client()
    script = client.get("/static/wizard.js").get_data(as_text=True)

    assert 'fetch("/api/setup")' in script
    assert 'openai_api_key' in script
    assert 'setupKeyInput.value = ""' in script
    assert "localStorage" not in script
    assert "sessionStorage" not in script


def test_main_run_is_the_default_and_review_mentions_enabled_ai(tmp_path):
    client = create_app(tmp_path).test_client()
    html = client.get("/").get_data(as_text=True)

    assert 'name="mode" value="live" checked' in html
    assert "Main run" in html
    assert "Demo run" in html
    assert "Main run is the default for the complete workflow; choose Demo run for a fast preview without crawling submitted websites." in html
    assert "AI reports enabled" in html
