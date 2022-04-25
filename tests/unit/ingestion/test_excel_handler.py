import os
import pandas as pd
import pathlib
import tempfile
from moto import mock_s3

file_abs_dir = pathlib.Path(__file__).parent.absolute()


@mock_s3
def test_process_all_excel_files(excel_handler, excel_content_as_dataframe):

    s3hook = excel_handler.s3hook
    s3hook.create_bucket("sonder-datalake-test", "us-sfo1-1")
    s3hook.load_file(
        os.path.join(file_abs_dir, "data/test.xlsx"),
        "test/working/testdata/test.xlsx",
        "sonder-datalake-test",
    )

    returned_uri = excel_handler._process_all_excel_files(
        "s3://sonder-datalake-test/test/working/testdata"
    )
    keys = s3hook.list_keys(
        "sonder-datalake-test", prefix="test/working/testdata/transformed_testdata"
    )

    count = 0
    for key in keys:
        if key.endswith(".csv"):
            count += 1
            with tempfile.NamedTemporaryFile(mode="w", suffix="csv", dir=".") as fd:
                s3hook.download_file("sonder-datalake-test", key, fd.name)
                df = pd.read_csv(fd.name)

    assert count == 1
    assert df.equals(excel_content_as_dataframe)
    assert returned_uri == "s3://sonder-datalake-test/test/working/testdata/transformed_testdata/"


@mock_s3
def test_read_and_convert_excel(excel_handler, excel_content_as_dataframe):

    file_path = os.path.join(file_abs_dir, "data/test.xlsx")

    with tempfile.TemporaryDirectory() as tmpdir:
        output_file_path = excel_handler._read_and_convert_excel_to_csv(file_path, tmpdir)
        df = pd.read_csv(output_file_path, header=0, index_col=None)

        output_file_path = excel_handler._read_and_convert_excel_to_csv(
            file_path, tmpdir, chunk_size=3
        )
        df_chunk_size_3 = pd.read_csv(output_file_path, header=0, index_col=None)

        output_file_path = excel_handler._read_and_convert_excel_to_csv(
            file_path, tmpdir, chunk_size=4
        )

        df_chunk_size_4 = pd.read_csv(output_file_path, header=0, index_col=None)

    assert df.equals(excel_content_as_dataframe)
    assert df_chunk_size_3.equals(excel_content_as_dataframe)
    assert df_chunk_size_4.equals(excel_content_as_dataframe)
