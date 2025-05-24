import boto3

# Replace with your AWS credentials
aws_access_key_id = 'AKIAQTNBAZB25AH7C75Q'
aws_secret_access_key = 'yJXUfBnl5L7kbUyQu6dFnVl4y2NPMwI2xGcIdfci'

# Replace with the region where your table is located
region_name = 'us-east-1'

# Create a DynamoDB client
dynamodb = boto3.client('dynamodb',
                        aws_access_key_id=aws_access_key_id,
                        aws_secret_access_key=aws_secret_access_key,
                        region_name=region_name)

# Specify the table name
table_name = 'raxContact'

# Scan the table to retrieve all items
response = dynamodb.scan(TableName=table_name)

# Print the retrieved data
for item in response['Items']:
   print(item)
