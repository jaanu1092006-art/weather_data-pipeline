

USE ROLE ACCOUNTADMIN;
USE DATABASE WEATHER_DB;
USE SCHEMA WEATHER_SCHEMA;   


CREATE STORAGE INTEGRATION IF NOT EXISTS my_s3_integration
TYPE = EXTERNAL_STAGE
STORAGE_PROVIDER = S3
ENABLED = TRUE
STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::648955503524:role/snowflak__s3'
STORAGE_ALLOWED_LOCATIONS = (
    's3://apii-weatherrr/'
);

DESC STORAGE INTEGRATION my_s3_integration;


CREATE OR REPLACE STAGE my_s3_stage
URL='s3://apii-weatherrr/'
STORAGE_INTEGRATION = my_s3_integration;

LIST @my_s3_stage;


CREATE TABLE IF NOT EXISTS weather_data (
    raw_data VARIANT
);


CREATE OR REPLACE FILE FORMAT json_format
    TYPE = 'JSON'
    STRIP_OUTER_ARRAY = FALSE
    IGNORE_UTF8_ERRORS = TRUE;


CREATE OR REPLACE PIPE weather_pipe
AUTO_INGEST = TRUE
AS
COPY INTO weather_data
FROM @my_s3_stage
FILE_FORMAT = (FORMAT_NAME = json_format)
PATTERN = 'weather-[0-9]{10}\\.json';

SHOW PIPES LIKE 'weather_pipe';



SELECT $1 FROM @my_s3_stage LIMIT 10;

-- Pipe Status Check Cheyyn:
SELECT SYSTEM$PIPE_STATUS('weather_pipe');


ALTER PIPE weather_pipe REFRESH;


SELECT COUNT(*) FROM weather_data;


COPY INTO weather_data
FROM @my_s3_stage
FILE_FORMAT = (FORMAT_NAME = json_format)
PATTERN = 'weather-[0-9]{10}\\.json';

SELECT COUNT(*) FROM @my_s3_stage;

SELECT
    raw_data:city::STRING AS city,
    raw_data:temperature::FLOAT AS temperature,
    raw_data:humidity::FLOAT AS humidity,
    raw_data:time::STRING AS time
FROM weather_data
ORDER BY time DESC
LIMIT 10;


SELECT SYSTEM$PIPE_STATUS('weather_pipe');