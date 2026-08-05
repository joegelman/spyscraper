from ci.fetch import extract_page_metadata


def test_extract_page_metadata_reads_title_and_headings():
    html = """
    <html>
      <head><title> Example Page </title></head>
      <body><main><h1>Primary promise</h1><h2>Supporting proof</h2></main></body>
    </html>
    """

    title, headings, published = extract_page_metadata(
        html, "https://alpha.example/post"
    )

    assert title == "Example Page"
    assert headings == ["Primary promise", "Supporting proof"]
    assert published is None


def test_extract_page_metadata_normalizes_publication_month():
    html = """
    <html>
      <head>
        <title>Release note</title>
        <meta property="article:published_time" content="2025-04-17T12:30:00Z">
      </head>
      <body><article><h1>April release</h1></article></body>
    </html>
    """

    _, _, published = extract_page_metadata(
        html, "https://alpha.example/releases/april"
    )

    assert published == "2025-04"
