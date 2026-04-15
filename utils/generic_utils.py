# Import langchain prompts
from langchain.prompts.chat import SystemMessagePromptTemplate
from langchain.prompts.chat import HumanMessagePromptTemplate
from langchain.prompts.chat import ChatPromptTemplate
import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment
from io import BytesIO
from datetime import datetime
from azure.storage.blob import BlobServiceClient
import re
import json
import sqlparse
# from vision_chatbot_config import Config
from vision_chatbot_config import Config
from prompt_template import prompts

# Configuring models
config = Config()

def build_template():
    # This is the the function that builds the prompt template
    """
    This function builds the prompt template by creating system and human message prompts and then combining them into a chat prompt.
    """
    messages = []
    template = """You are a SQL master expert capable of writing complex SQL query in SSMS (SQL SERVER MANAGEMENT STUDIO) format."""
    system_message_prompt = SystemMessagePromptTemplate.from_template(template=template)
    messages.append(system_message_prompt)
    human_message = HumanMessagePromptTemplate.from_template(str(prompts[config.prompt_template_version]))
    messages.append(human_message)
    chat_prompt = ChatPromptTemplate.from_messages(messages)
    return chat_prompt

def Eval_build_template():
    # This is the the function that builds the prompt template
    """
    This function builds the prompt template by creating system and human message prompts and then combining them into a chat prompt.
    """
    messages = []
    template = """Your job is to evaluate the nl-to-sql engine."""
    system_message_prompt = SystemMessagePromptTemplate.from_template(template=template)
    messages.append(system_message_prompt)
    human_message = HumanMessagePromptTemplate.from_template(str(prompts[config.prompt_template_version_sql_evaluate]))
    messages.append(human_message)
    chat_prompt = ChatPromptTemplate.from_messages(messages)
    return chat_prompt

def few_shot_embeddings(few_shot_db,query):
    # Function that Retrieves relevant documents from a table database based on a given query.
    try:
        matched_documents=few_shot_db.similarity_search(query=query, k=config.documents_retriew['No_of_fewshot'], search_type='hybrid')
        matched_few_shot_data = ""
        for i, document in enumerate(matched_documents, start=1):
            question = document.page_content
            answer = document.metadata['answer']
            few_shot_data = (
                f"{i}. Question: {question}\\n"
                f"SQL_Query: {answer}\\n\\n"
            )
            # matched_few_shot_data.append(few_shot_data)
            matched_few_shot_data += few_shot_data
        return matched_few_shot_data.strip()
    except Exception as e:
        print("Error occurred while retrieving few-shot embeddings:", str(e))
        
def rephrase_query_prompt(bl_index, query):
    messages = [
    (
        "system", str(prompts[config.prompt_template_version_b_logic])
    )
    ]

    docs = bl_index.similarity_search(
    query=query,
    k=config.documents_retriew['No_of_b_logic'],
    search_type="hybrid"
    )
    business_logic = ""
    for index, doc in enumerate(docs): 
        business_logic += "Business Logic: {}".format(index+1) + "\n"
        business_logic = business_logic + doc.page_content
        business_logic += "\n\n"

    prompt_template = ChatPromptTemplate.from_messages(messages)
    prompt = prompt_template.invoke({"business_logic":business_logic, "user_question":query})
    return prompt, business_logic

def matched_table_embeddings(table_db,query):
    """
    Retrieves relevant documents from a table database based on a given query.
    Args:
        table_db (TableDatabase): The table database to retrieve documents from.
        query (str): The query to search for relevant documents.
    Returns:
        List[str]: A list of matched tables data. Each element in the list is a string in the format
        "{dataset_name}.{table_name}|table belongs to {tble_group} group|primary_keys:{primary_key}|Table_relationships:{relationships}|sample_data:{sample_data}".
    Raises:
        Exception: If an error occurs while retrieving table embeddings.
    """
    try:
        docs = table_db.similarity_search(query=query, k=config.documents_retriew['No_of_table'], search_type='similarity', search_kwargs={'lambda_mult': 1}, filter=None)
        matched_tables_data=""
        for i, document in enumerate(docs, start=1):
            page_content = document.page_content
            description = json.loads(page_content)  # Convert the JSON string back to a dictionary
            dataset_name = document.metadata['dataset_name']  # Extract the dataset name from the dictionary
            table_name = document.metadata['table_name']
            tble_group = document.metadata['table_grouping']
            primary_key = document.metadata['primary_keys']
            relationships = document.metadata['table_relationships']
            sample_data = document.metadata['sample_data']
            table_data = (
                f"{i}. Table_name: {dataset_name}.{table_name}\n"
                f"Table_description: {description}\n"
                f"table_group: {tble_group}\n"
                f"primary_key: {primary_key}\n"
                f"Table_relationships: {relationships}\n"
                f"sample_data: {sample_data}\n\n"
            )
            matched_tables_data += table_data
        return matched_tables_data
    except Exception as e:
        print("Error occurred while retrieving table embeddings:", str(e))
        raise e 

def matched_column_embeddings(column_db,query):

    """
    Retrieves relevant columns from a column database based on a given query.

    Args:
        column_db (TableDatabase): The column database to retrieve columns from.
        query (str): The query to search for relevant columns.

    Returns:
        str: A string containing the matched columns data. Each column is represented as a string in the format
        "{i}. Column_name: {column_name}\nTable_name: {dataset_name}.{table_name}\nDescription: {description}\nData_type: {data_type}\n\n"
    Raises:
        Exception: If an error occurs while retrieving column embeddings.
    """
    try:
        docs = column_db.similarity_search(query=query, k=config.documents_retriew['No_of_column'], search_type='similarity', search_kwargs={'lambda_mult': 1})
        matched_columns_data=""
        for i, document in enumerate(docs, start=1):
            page_content = document.page_content
            description = json.loads(page_content)  # Convert the JSON string back to a dictionary
            dataset_name = document.metadata['dataset_name']  # Extract the dataset name from the dictionary
            table_name = document.metadata['table_name']
            column_name = document.metadata['column_name']
            data_type = document.metadata['data_type']
            column_data = (
                f"{i}. Column_name: {column_name}\\n"
                f"Table_name: {dataset_name}.{table_name}\\n"
                f"Description: {description}\\n"
                f"Data_type: {data_type}\\n\\n"
            )
            matched_columns_data += column_data
        return matched_columns_data
    except Exception as e:
        print("Error occurred while retrieving column embeddings:", str(e))
        raise e

def remove_special_characters(input_string):  # used for removing special characters from mail ids 
    """
    Removes special characters from the input string.

    Args:
        input_string (str): The string from which special characters need to be removed.

    Returns:
        str: The input string with special characters removed.

    This function uses regular expressions to remove special characters from the input string.
    It defines a pattern to match any character that is not a letter, number, or whitespace.
    """   
    pattern = r'[^a-zA-Z0-9\s]'   
    cleaned_string = re.sub(pattern, '', input_string)     
    return cleaned_string 

def clean_query(query):
    """
    Clean a given query by removing any unnecessary characters and formatting it properly.

    :param query: The query to be cleaned
    :type query: str
    :return: The cleaned query
    :rtype: str
    """
    query = query.replace('```sql', '').replace('```', '').replace('\\n', ' ').replace('"', '').replace('\\', '').strip()
    cleaned_query = sqlparse.format(query, strip_comments=True, reindent=True, keyword_case='upper')
      # Remove double quotes
    return cleaned_query.strip()
    
def append_to_excel_on_blob(file_name, user_name, user_query, rephrased_query, sql_query, token_used, output_message, evaluation_message, execution_time, overall_time):

    """
    Appends the user query and SQL query to an Excel file stored in an Azure Blob Storage container.

    Args:
        file_name (str): The name of the Excel file.
        user_name (str): The name of the user.
        user_query (str): The user's query.
        sql_query (str): The SQL query.
        token_used (str): The type of token used (e.g. API key or Azure AD token).
        prompts (str): The prompts used to generate the SQL query.
        group_belongs (str): The group that the user belongs to.
        user_group (str): The group that the user added.
        output_message (str): The output message from the LLM.
        prompt_version (str): The version of the prompt used.
        execution_time (float): The time taken to execute the SQL query in seconds.
        overall_time (float): The overall time taken to generate the SQL query and execute it in seconds.

    Returns:
        None
    """
    try:
        # Connect to the Azure Blob Storage container
        blob_service_client = BlobServiceClient.from_connection_string(config.secrets["storage"]["connection_string"])
        # Set the file path within the container
        file_path = f"{file_name}"
        # Check if the file already exists
        blob_client = blob_service_client.get_blob_client(container=config.storage['AZURE_CONTAINER_NAME'], blob=file_path)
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
            worksheet.title = 'SQL_Records'
            worksheet.append(['User Name','Timestamp', 'User Question', 'Rephrased Question', 'SQL Query', 'Token Used', 'Generated output', 'Evaluation message','LLM Execution Time(in sec.)', 'Overall Time(in sec.)'])
            # Set alignment for cells
            for col_num, col_letter in enumerate(worksheet.columns, start=1):
                column = get_column_letter(col_num)
                worksheet.column_dimensions[column].width = 30
                for cell in worksheet[column]:
                    cell.alignment = Alignment(horizontal='left', vertical='center')

        # Append the user query and SQL query to the worksheet
        worksheet.append([user_name, datetime.now().strftime('%Y-%m-%d %H:%M:%S'),user_query, rephrased_query, sql_query, token_used, output_message, evaluation_message, execution_time, overall_time])

        # Save the workbook to a memory stream
        memory_stream = BytesIO()
        workbook.save(memory_stream)
        # Upload the updated workbook to the Azure Blob Storage container
        blob_client.upload_blob(data=memory_stream.getvalue(), overwrite=True)
        print("SQL logs stored to Excel file on Azure Blob Storage successfully.")
    except Exception as e:
        print(f"Error storing SQL logs to Azure Blob Storage: {str(e)}")

