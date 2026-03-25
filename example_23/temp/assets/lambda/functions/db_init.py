import json
import boto3
import os
from aws_lambda_powertools import Logger
import psycopg2
import uuid
import numpy as np
import pandas as pd
from io import StringIO

LOGGER = Logger(serialize_stacktrace=True)

secret_arn = os.environ['DB_SECRET_ARN']
feedback_table_name = os.environ['FEEDBACK_TABLE_NAME']

def lambda_handler(event, context):
    bucket_name = event['detail']['bucket']['name']
    bucket_key = event['detail']['object']['key']

    LOGGER.info("Starting database initialization...")
    try:
        LOGGER.info(f"Getting secret from: {secret_arn}")
        
        # Get database credentials
        session = boto3.session.Session()
        secrets_client = session.client('secretsmanager')
        secret = json.loads(
            secrets_client.get_secret_value(SecretId=secret_arn)['SecretString']
        )
        
        # Read CSV file from S3
        LOGGER.info(f"Reading CSV from S3: {bucket_name}/{bucket_key}")
        s3_client = boto3.client('s3')
        csv_obj = s3_client.get_object(Bucket=bucket_name, Key=bucket_key)
        csv_content = csv_obj['Body'].read().decode('utf-8')
        
        # Load into pandas DataFrame
        df = pd.read_csv(
            StringIO(csv_content), 
            keep_default_na=True,  # Treats empty strings and other NA values as NaN
            na_values=['', 'NULL', 'null', 'NaN']  # Additional strings to treat as NaN
            )
        df['id'] = [str(uuid.uuid4()) for _ in range(len(df))]
        df = df.replace({np.nan: None})
        LOGGER.info(f"Successfully loaded CSV with {len(df)} rows")
        
        # Connect to database
        LOGGER.info("Connecting to database...")
        conn = psycopg2.connect(
            host=secret['host'],
            port=secret['port'],
            database=secret['dbname'],
            user=secret['username'],
            password=secret['password']
        )
        
        # Create cursor
        cur = conn.cursor()
        
        extensions_sql = """
        CREATE EXTENSION IF NOT EXISTS aws_commons;
        CREATE EXTENSION IF NOT EXISTS vector;
        CREATE EXTENSION IF NOT EXISTS aws_s3;
        """
        
        LOGGER.info("Creating extensions if not exists...")
        cur.execute(extensions_sql)
        conn.commit()
        LOGGER.info("Extensions creation confirmed")
        
        # create a table, if it does not exist
        create_table_sql = """
CREATE TABLE IF NOT EXISTS "%s" (
    id UUID PRIMARY KEY,
    statement_text TEXT,
    issue_description TEXT,
    suggestion_description TEXT,
    combined_text TEXT GENERATED ALWAYS AS (
        COALESCE(statement_text, '') || ' ' || 
        COALESCE(issue_description, '') || ' ' || 
        COALESCE(suggestion_description, '')
    ) STORED,
    embedding vector(1024)
);
                """

        # Execute the statements with parameters
        LOGGER.info("Creating table if not exists...")
        cur.execute(create_table_sql % feedback_table_name)
        conn.commit()
        LOGGER.info("Table creation confirmed")


        try:
            # Convert DataFrame to list of tuples for insertion
            cols = ['id'] + [col for col in df.columns if col != 'id']
            df = df[cols]
            values = [tuple(x) for x in df.to_numpy()]
            
            # Generate the INSERT query
            columns = ','.join(df.columns)
            # Create the value placeholders
            value_placeholders = ','.join(['%s'] * len(df.columns))
            
            insert_query = f"""
                INSERT INTO {feedback_table_name} ({columns})
                VALUES ({value_placeholders})
            """
            
            # Execute batch insert
            LOGGER.info("Starting batch insert...")
            cur.executemany(insert_query, values)
            conn.commit()
            
            LOGGER.info(f"Successfully inserted {len(df)} rows into {feedback_table_name}")
            
        finally:
            cur.close()
            conn.close()
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Successfully imported {len(df)} rows to database',
                'rows_processed': len(df)
            })
        }
        
    except Exception as e:
        LOGGER.exception(f"Error during data import: {str(e)}")
        raise e
