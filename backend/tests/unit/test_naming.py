import pytest

from sentinel.intelligence.naming import (
    Merge,
    MergeMethod,
    Name,
    SameVendor,
    Separate,
    merge_products,
    merge_vendors,
    names_nothing,
    product_key,
    vendor_key,
)

RENAMED = SameVendor(("Meta Platforms", "Facebook"), "It changed its name.", "https://reports.test/name")


def named(*texts: str, kev: str = "") -> list[Name]:
    return [Name(number, text, text == kev, uses=1) for number, text in enumerate(texts, 1)]


def pairs(names: list[Name], merges: list[Merge]) -> dict[str, str]:
    text = {name.id: name.text for name in names}
    return {text[merge.entity_id]: text[merge.into_id] for merge in merges}


@pytest.mark.case("G2-01.1")
@pytest.mark.parametrize(
    "name",
    [
        "microsoft",
        "MICROSOFT",
        "Microsoft Corporation",
        "Microsoft, Inc.",
        "Micro-soft Co., Ltd.",
        "Microsoft®",
    ],
)
def test_vendors_written_differently_are_one(name: str) -> None:
    assert vendor_key(name) == vendor_key("Microsoft")


@pytest.mark.case("G2-01.1")
@pytest.mark.parametrize(
    ("name", "other"),
    [
        ("Cisco IOS XE Software", "ios_xe_software"),
        ("Cisco Cisco Catalyst", "Catalyst"),
        ("IOS XE Web UI", "IOS XE  Web-UI"),
        ("Cisco", "cisco"),
        ("Prime 3.10", "prime_3.10"),
    ],
)
def test_products_written_differently_are_one(name: str, other: str) -> None:
    assert product_key(name, {"cisco"}) == product_key(other, {"cisco"})


@pytest.mark.case("G2-01.2")
@pytest.mark.parametrize(
    ("name", "other"),
    [
        ("Notepad", "Notepad++"),
        ("C", "C#"),
        ("Server 1.2", "Server 12"),
        ("Server 1 2", "Server 12"),
        ("Windows 10", "Windows 11"),
        ("SharePoint", "SharePoint Server"),
        ("Ciscoworks", "Works"),
    ],
)
def test_products_with_similar_names_stay_apart(name: str, other: str) -> None:
    assert product_key(name, {"cisco"}) != product_key(other, {"cisco"})


@pytest.mark.case("G2-01.2")
def test_vendors_with_similar_names_stay_apart() -> None:
    names = named("Linux", "Linux Foundation", "Array Networks", "Array", "Co", "Company", "漢字", "漢語")
    assert merge_vendors(names, [], [], {}) == []


@pytest.mark.case("G2-01.2")
def test_a_product_is_only_matched_within_its_vendor() -> None:
    products = {1: [Name(3, "Firewall", True, 1)], 2: [Name(4, "Firewall", True, 1)]}
    assert merge_products(products, {1: ["A"], 2: ["B"]}, [], {}) == []


@pytest.mark.case("G2-01.5")
def test_a_reviewed_decision_joins_names_and_says_why() -> None:
    names = named("facebook", "Facebook", "META PLATFORMS", "Meta Platforms, Inc.", kev="META PLATFORMS")
    merges = merge_vendors(names, [RENAMED], [], {})
    assert pairs(names, merges) == dict.fromkeys(
        ["facebook", "Facebook", "Meta Platforms, Inc."], "META PLATFORMS"
    )
    assert [merge.method for merge in merges] == [
        MergeMethod.REVIEW,
        MergeMethod.REVIEW,
        MergeMethod.SPELLING,
    ]
    assert (merges[0].reason, merges[0].source_url) == (RENAMED.reason, RENAMED.url)


@pytest.mark.case("G2-01.3")
def test_a_reviewed_decision_takes_back_a_merge_by_the_rule() -> None:
    names = named("Acme", "ACME", "acme")
    separate = [Separate("ACME", None, "Another company.")]
    assert pairs(names, merge_vendors(names, [], separate, {})) == {"acme": "Acme"}
    separate = [Separate("X", "ACME", "Another product.")]
    assert pairs(names, merge_products({9: names}, {9: ["x", "X"]}, separate, {})) == {"acme": "Acme"}


@pytest.mark.case("G2-01.7")
def test_the_shown_name_is_cisas_and_then_stays() -> None:
    names = named("Acme", "ACME", "acme", kev="ACME")
    assert set(pairs(names, merge_vendors(names, [], [], {})).values()) == {"ACME"}
    assert set(pairs(names, merge_vendors(names, [], [], {1: 3})).values()) == {"acme"}


@pytest.mark.case("G2-01.8")
def test_placeholders_name_nothing() -> None:
    assert all(map(names_nothing, ["n/a", "", "[UNKNOWN]", "-", "Multiple Products", "multiple chipsets"]))
    assert not any(map(names_nothing, ["Multiplex", "Unknown Horizons", "NAS"]))
