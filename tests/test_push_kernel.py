"""Compatibility wrapper for push kernel tests."""

import unittest


def load_tests(loader, tests, pattern):
    from tests.tools.kaggle_runs import test_push_kernel

    return loader.loadTestsFromModule(test_push_kernel)
