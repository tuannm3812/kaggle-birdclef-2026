"""Discovery entrypoint for Kaggle metadata validation tests."""


def load_tests(loader, tests, pattern):
    """Load nested metadata validation tests for unittest discovery."""

    from tests.tools.kaggle_runs import test_validate_metadata

    return loader.loadTestsFromModule(test_validate_metadata)
