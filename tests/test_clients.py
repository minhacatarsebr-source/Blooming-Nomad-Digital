import pytest

import clients


def test_google_ads_id_strips_dashes():
    assert clients.normalize("google_ads", "customer_id", "123-456-7890") == "1234567890"


def test_google_ads_id_rejects_wrong_length():
    with pytest.raises(clients.ClientError):
        clients.normalize("google_ads", "customer_id", "12345")


def test_meta_id_gets_act_prefix():
    assert clients.normalize("meta_ads", "ad_account_id", "123456") == "act_123456"


def test_unknown_platform_and_field():
    with pytest.raises(clients.ClientError):
        clients.normalize("orkut", "id", "1")
    with pytest.raises(clients.ClientError):
        clients.normalize("ga4", "customer_id", "1")


def test_add_set_and_pending(tmp_path):
    c = clients.add("Hanno Test", name="Hanno", base=tmp_path)
    assert c["slug"] == "hanno-test"
    assert clients.missing_required(c) == ["google_ads"]
    c = clients.set_account("hanno-test", "google_ads", {"customer_id": "111-222-3333"}, base=tmp_path)
    assert clients.configured(c) == ["google_ads"]
    assert clients.missing_required(c) == []
    assert clients.load("hanno-test", base=tmp_path)["platforms"]["google_ads"]["customer_id"] == "1112223333"


def test_add_duplicate_fails(tmp_path):
    clients.add("x", base=tmp_path)
    with pytest.raises(clients.ClientError):
        clients.add("x", base=tmp_path)


def test_invalid_set_does_not_save(tmp_path):
    clients.add("x", base=tmp_path)
    with pytest.raises(clients.ClientError):
        clients.set_account("x", "google_ads", {"customer_id": "abc"}, base=tmp_path)
    assert clients.load("x", base=tmp_path)["platforms"]["google_ads"] == {}


def test_every_real_client_file_is_valid():
    for c in clients.list_all():
        for platform, account in c["platforms"].items():
            for field, value in account.items():
                assert clients.normalize(platform, field, value) == value, (c["slug"], platform, field)
