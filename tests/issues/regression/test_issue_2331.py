"""Earnings tables split by a page break lost their column headers.

GitHub Issue: https://github.com/dgunning/edgartools/issues/2331

Caterpillar's Q4 2024 earnings release (8-K 0000018230-25-000004, exhibit 99.1, committed under
tests/fixtures/html_gz/cat/8k_2025) breaks its tax reconciliation across four blocks, one per
page. Only the first block carries the header row; the next three came out with the columns
Col_0..Col_3, the "%" that belongs to the rate column sitting in a column of its own.

A table with no title of its own and only placeholder columns now takes the previous table's
column names, after dropping trailing columns that hold nothing but a unit marker. The values
of the three continuation blocks read under the headers of the block they continue:
Three Months Ended December 31, 2023 shows $3,152M of profit before taxes, $676M of provision
and a 21.4% rate, and the twelve-month 2023 block $13,539M, $2,900M and 21.4%.

The unit of a row is still typed from its label, so "Annual effective tax rate, excluding
discrete items" stays `pure` in these blocks exactly as it is in the first block (GH #2178).
"""
import gzip
from pathlib import Path
from types import SimpleNamespace

import pytest

from edgar.earnings import EarningsRelease

pytestmark = pytest.mark.fast

FIXTURE = (Path(__file__).parents[2] / "fixtures" / "html_gz" / "cat" / "8k_2025"
           / "cat_exx991x4qx2024xearning.htm.gz")

HEADERS = ['Profit Before Taxes', 'Provision (Benefit) for Income Taxes', 'Effective Tax Rate']


@pytest.fixture(scope="module")
def release():
    html = gzip.decompress(FIXTURE.read_bytes()).decode("utf-8")
    return EarningsRelease(SimpleNamespace(content=html, document=FIXTURE.name[:-3]), "1231")


def _tax_block(release, period):
    """The tax reconciliation block whose first row is `period` - U.S. GAAP."""
    for table in release.tables:
        index = [str(label) for label in table.dataframe.index]
        if index and index[0] == period:
            return table
    raise AssertionError(f"no table starts with {period!r}")


@pytest.fixture(scope="module")
def continuation(release):
    return _tax_block(release, "Three Months Ended December 31, 2023 - U.S. GAAP")


def test_continuation_takes_over_the_column_headers(continuation):
    assert list(continuation.dataframe.columns) == HEADERS


def test_no_statement_keeps_placeholder_columns(release):
    """A one-column footnote list is still allowed to have no header of its own."""
    for table in release.tables:
        columns = [str(column) for column in table.dataframe.columns]
        if len(columns) < 2:
            continue
        assert not all(column.startswith('Col_') for column in columns), (
            f"table {table.raw_index} kept placeholder columns {columns}")


def test_quarter_and_full_year_values_read_under_their_headers(continuation, release):
    row = continuation.dataframe.loc["Annual effective tax rate, excluding discrete items"]
    assert row['Profit Before Taxes'] == 3152.0
    assert row['Provision (Benefit) for Income Taxes'] == 676.0
    assert row['Effective Tax Rate'] == 21.4

    full_year = _tax_block(release, "Twelve Months Ended December 31, 2023 - U.S. GAAP")
    assert list(full_year.dataframe.columns) == HEADERS
    annual = full_year.dataframe.loc["Annual effective tax rate, excluding discrete items"]
    assert annual['Profit Before Taxes'] == 13539.0
    assert annual['Provision (Benefit) for Income Taxes'] == 2900.0
    assert annual['Effective Tax Rate'] == 21.4
