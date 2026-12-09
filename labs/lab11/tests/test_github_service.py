import base64
from unittest.mock import MagicMock, patch

import github_service


def test_fetch_repository_readme_limits_long_readme_to_4000_characters():
    readme = "A" * 5000
    encoded_content = base64.b64encode(readme.encode("utf-8")).decode("utf-8")

    fake_response = MagicMock()
    fake_response.status_code = 200
    fake_response.json.return_value = {"content": encoded_content}

    with patch("github_service.requests.get", return_value=fake_response):
        result = github_service.fetch_repository_readme("owner", "repo")

    assert len(result) == 4000