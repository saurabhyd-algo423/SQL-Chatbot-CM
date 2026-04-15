# Import azure Libraries
from azure.storage.filedatalake import DataLakeServiceClient
from langchain_openai import AzureOpenAIEmbeddings

# Standard library imports
import os
from datetime import timedelta, datetime
from io import BytesIO
from vision_chatbot_config import Config

# Third-party library imports
import pandas as pd
import pyodbc
from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions
import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment
from utils.dataframe_utils import rename_columns

# Configuring models
config = Config()

# Use AzureOpenAIEmbeddings with an Azure account
embeddings = AzureOpenAIEmbeddings(
    azure_deployment=config.openai["embed_model_deployment_name"],
    openai_api_version=config.openai["openai_api_version"],
    azure_endpoint=config.secrets["openai"]["openai_endpoint"],
    api_key=config.secrets["openai"]["openai_api_key"],
)

print("Establishing Blob service client.")
blob_service_client = BlobServiceClient.from_connection_string(config.secrets['storage']['connection_string']) 

def create_folder(connection_string, container_name, folder_name):
    """
    A function that creates a folder in a specified container using the provided connection string, container name, and folder name.
    Returns the directory client for the created folder.
    """
    # Initialize Data Lake Service Client
    datalake_service_client = DataLakeServiceClient.from_connection_string(connection_string)
 
    # Get File System Client
    file_system_client = datalake_service_client.get_file_system_client(container_name)
 
    # Create/Get Directory Client for the folder
    directory_client = file_system_client.get_directory_client(folder_name)
 
    # Create the folder if it does not exist
    directory_client.create_directory()
    return directory_client

def get_dataFrom_database(query, mapping_dict):
    """
    A function that gets data from a database based on the provided query and mapping dictionary.
    
    Parameters:
        query: str - The SQL query to be executed to fetch data from the database.
        mapping_dict: dict - A dictionary mapping old column names to new column names for renaming.
    
    Returns:
        DataFrame - A pandas DataFrame containing the data fetched from the database after processing.
    """
    # try:
    with pyodbc.connect("Driver={ODBC Driver 17 for SQL Server}"+\
            f";Server=tcp:{config.secrets['synapse']['server_name']},1433;Database={config.secrets['synapse']['database']};Authentication=SqlPassword;Uid={config.secrets['synapse']['user_name']};Pwd={config.secrets['synapse']['password']};Encrypt=yes;TrustServerCertificate=no;") as SYNAPSE_SERVER_CONNECTION:
        cursor = SYNAPSE_SERVER_CONNECTION.cursor()
        cursor.execute(f"{query}")
        rows = cursor.fetchall()
        # Get the column names from the cursor description
        columns = [column[0] for column in cursor.description]
        # Create a pandas DataFrame from the rows and column names
        df = pd.DataFrame.from_records(rows, columns=columns)
        # Rename the columns
        df = rename_columns(df, mapping_dict)
        # Remove duplicates
        initial_rows = df.shape[0]
        df.drop_duplicates(inplace=True)
        final_rows = df.shape[0]
        num_duplicates = initial_rows - final_rows
        if num_duplicates > 0:
            print(f"Ohh we found {num_duplicates} duplicates found in the result.")
        else:
            print("No duplicates found in the result.")
        if len(df) !=0 :
            print(df.head())
            print(len(df))
        else:
            df=pd.DataFrame()
        return df
    
    
def save_table_to_blob(local_file_path:str,df:pd.DataFrame, directory_client,folder_name,container_name):
    """
    Save a pandas DataFrame to a blob in Azure Blob Storage.

    Args:
        local_file_path (str): The local file path where the DataFrame will be saved.
        df (pd.DataFrame): The DataFrame to be saved.
        directory_client: The Azure Blob Storage directory client.
        folder_name (str): The name of the folder in the directory.
        container_name (str): The name of the Azure Blob Storage container.

    Returns:
        None
    Raises:
        Exception: If an error occurs while uploading the DataFrame to the blob.

    """
    print("Uploading it to blob")
    try:
        # store dataframe to excel with index starting from 1
        df = df.reset_index(drop=True) # reset index
        df.index = df.index + 1 # start index from 1
        df.to_excel(local_file_path) # save to excel file
        blob=local_file_path.split("/")[-1] # get blob name
        file_client = directory_client.get_file_client(blob) # get file client
        # Upload the local file
        with open(local_file_path, "rb") as data:
            file_client.upload_data(data, overwrite=True)
        print(f"File '{blob}' uploaded to folder '{folder_name}' in container '{container_name}' successfully.")
        print("file uploaded on blob")   
        if os.path.isfile(local_file_path):
            try:
                os.remove(local_file_path)
                print(f"File {local_file_path} successfully deleted.")
            except Exception as e:
                print(f"Error: {e}")
                raise e
    except Exception as e:
        print("Error occurred while uploading table to Blob", str(e))
        raise e
    
def generate_link(blob_name,folder_name):
    """
    A function to generate a link for the given blob and folder name.
    
    Parameters:
        blob_name (str): The name of the blob.
        folder_name (str): The name of the folder containing the blob.
    
    Returns:
        str: The generated URL for the blob.
    
    Raises:
        Exception: If an error occurs during the process of generating the blob URL.
    """
    # Get the blob name from query parameters
    blob_service_client = BlobServiceClient.from_connection_string(config.secrets['storage']['connection_string'])
    if not blob_name:
        return print("Blob name is required")
    container_name = config.storage['AZURE_CONTAINER_NAME'] + '/' + folder_name
    try:
        # Generate the SAS token for the blob
        sas_token = generate_blob_sas(
            account_name=blob_service_client.account_name,
            container_name=container_name,
            blob_name=blob_name,
            account_key=blob_service_client.credential.account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(hours=1)
        )
        # Construct the URL with the SAS token
        blob_url = f"https://{blob_service_client.account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"
        print("Blob URL generated successfully")
        return blob_url
    except Exception as e:
        print("error: ", str(e))
        raise e

def append_to_excel(container_name, user_name,user_query, rquery, sql_query):
    """
    Appends the user query and SQL query to an Excel file stored in an Azure Blob Storage container.

    Args:
        container_name (str): The name of the container in the Azure Blob Storage.
        user_name (str): The name of the user.
        user_query (str): The user's query.
        sql_query (str): The SQL query.

    Returns:
        None
    """
    # Connect to the Azure Blob Storage container
    blob_service_client = BlobServiceClient.from_connection_string(config.secrets["storage"]["connection_string"])
    # Set the file path within the container
    file_path = f"/SQL_Records.xlsx"
    # Check if the file already exists
    blob_client = blob_service_client.get_blob_client(container=container_name, blob=file_path)
    if blob_client.exists():
        # Download the existing workbook from the Azure Blob Storage container
        downloaded_blob = blob_client.download_blob()
        # Load the workbook from the downloaded blob
        workbook = openpyxl.load_workbook(BytesIO(downloaded_blob.readall()))
        worksheet = workbook.active
    else:
        # Create a new workbook and worksheet
        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        worksheet.title = 'SQL_test_Records'
        worksheet.append(['User Name','Timestamp', 'User Question',  'Rephrased Query', 'SQL Query'])
        # Set alignment for cells
        for col_num, col_letter in enumerate(worksheet.columns, start=1):
            column = get_column_letter(col_num)
            worksheet.column_dimensions[column].width = 30
            for cell in worksheet[column]:
                cell.alignment = Alignment(horizontal='left', vertical='center')
    # Append the user query and SQL query to the worksheet
    worksheet.append([user_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S'),user_query, rquery, sql_query])
    # Save the workbook to a memory stream
    memory_stream = BytesIO()
    workbook.save(memory_stream)
    # Upload the updated workbook to the Azure Blob Storage container
    blob_client.upload_blob(data=memory_stream.getvalue(), overwrite=True)
    print("SQL query appended to Excel file successfully.")


