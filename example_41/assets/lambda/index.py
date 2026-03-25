import os
import json
import boto3
from datetime import datetime
import uuid

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

def handler(event, context):
    # Get environment variables
    bucket_name = os.environ['BUCKET_NAME']
    table_name = os.environ['TABLE_NAME']
    
    table = dynamodb.Table(table_name)
    
    try:
        # Example: Log the event
        log_entry = {
            'id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'event': json.dumps(event)
        }
        
        # Log to DynamoDB
        table.put_item(Item=log_entry)
        
        # Example: Write to S3
        s3_client.put_object(
            Bucket=bucket_name,
            Key=f"logs/{log_entry['timestamp']}.json",
            Body=json.dumps(log_entry)
        )
        
        return {
            'statusCode': 200,
            'body': json.dumps('Successfully processed event')
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps('Error processing event')
        }