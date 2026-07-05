from app.services.rag.chunker import TARGET_CHUNK_CHARS, chunk_text


def test_empty_text_returns_no_chunks() -> None:
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []
    assert chunk_text("tiny") == []  # below minimum useful size


def test_short_text_single_chunk() -> None:
    text = "This is a release note describing a breaking change in the API surface."
    chunks = chunk_text(text)
    assert len(chunks) == 1
    assert chunks[0].text == text
    assert len(chunks[0].chunk_hash) == 64


def test_heading_aware_splitting() -> None:
    text = (
        "## Breaking changes\n"
        + "The legacy router API was removed and must be migrated.\n\n"
        + "## Bug fixes\n"
        + "Fixed hydration mismatch errors in streaming mode for all users.\n"
    )
    chunks = chunk_text(text)
    assert len(chunks) == 2
    assert chunks[0].text.startswith("## Breaking changes")
    assert chunks[1].text.startswith("## Bug fixes")


def test_long_section_split_with_overlap() -> None:
    # ~10000 chars of varied text, no headings
    text = " ".join(f"sentence-{i} describes change number {i}." for i in range(400))
    chunks = chunk_text(text)
    assert len(chunks) >= 3
    assert all(len(c.text) <= TARGET_CHUNK_CHARS for c in chunks)


def test_duplicate_chunks_deduped() -> None:
    section = "Identical release note content that appears more than once in a feed."
    text = f"# A\n{section}\n# B\n{section}"
    chunks = chunk_text(text)
    # heading text differs but identical bodies under distinct headings survive;
    # exact duplicate whole-sections are deduped
    hashes = [c.chunk_hash for c in chunks]
    assert len(hashes) == len(set(hashes))


def test_hash_is_stable_and_case_insensitive() -> None:
    a = chunk_text("Breaking change: middleware signature updated significantly.")
    b = chunk_text("breaking change: MIDDLEWARE signature updated significantly.")
    assert a[0].chunk_hash == b[0].chunk_hash
