"""Discovery entrypoint for Kaggle run recording tests."""


def load_tests(loader, tests, pattern):
    """Load nested run recording tests for unittest discovery."""

    from tests.tools.kaggle_runs import test_record_run

    return loader.loadTestsFromModule(test_record_run)
