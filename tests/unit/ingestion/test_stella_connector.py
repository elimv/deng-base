from dengbase.ingestion.connector.stella_connector import convert_map_to_array, fix_qa_data


def test_convert_map_to_array(raw_stella_survey_data, mocker):

    mocker.patch(
        "dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute",
        return_value=raw_stella_survey_data,
    )

    convert_map_to_array("agent_star_rating", raw_stella_survey_data[0]["answers"])

    assert raw_stella_survey_data[0]["answers"]["agent_star_rating"][
        "dif_selected_options_list"
    ] == [{"integer_value": 5, "option_id": 19586, "option_text": "5"}]

    convert_map_to_array("agent_star_rating", raw_stella_survey_data[1]["answers"])
    assert (
        raw_stella_survey_data[1]["answers"]["agent_star_rating"]["dif_selected_options_list"] == []
    )


def test_fix_qa_data(raw_stella_qa_data, mocker):
    mocker.patch(
        "dengbase.ingestion.handler.csv_handler.SonderSnowflake.execute",
        return_value=raw_stella_qa_data,
    )

    fix_qa_data(raw_stella_qa_data[0])

    print(raw_stella_qa_data)

    assert raw_stella_qa_data[0]["dif_questions_list"] == [
        {
            "question_text": "Convey Empathy",
            "selected_options": {
                "123": {
                    "option_text": "Still " "Developing",
                    "score": 2.0,
                    "selected_option_key": "123",
                }
            },
            "dif_selected_options_list": [
                {"option_text": "Still " "Developing", "score": 2.0, "selected_option_key": "123"}
            ],
        },
        {
            "question_text": "Engage Personably",
            "selected_options": {
                "456": {
                    "option_text": "Still " "Developing",
                    "score": 2.0,
                    "selected_option_key": "456",
                }
            },
            "dif_selected_options_list": [
                {"option_text": "Still " "Developing", "score": 2.0, "selected_option_key": "456"}
            ],
        },
    ]
