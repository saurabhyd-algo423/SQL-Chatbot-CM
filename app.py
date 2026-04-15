# Standard library imports
import logging
import sys
import os
import re
import time
import traceback
from datetime import datetime
import pandas as pd
from flask import Flask, request, jsonify
from utils.azure_func_utils import save_table_to_blob, create_folder, get_dataFrom_database, generate_link, append_to_excel
from utils.generic_utils import Eval_build_template, append_to_excel_on_blob,remove_special_characters, matched_column_embeddings, matched_table_embeddings, few_shot_embeddings, build_template, clean_query, rephrase_query_prompt
from utils.dataframe_utils import mapped_columns
from utils.create_index_utils import load_index, create_index

# Azure library imports
from langchain_openai import AzureChatOpenAI, AzureOpenAIEmbeddings
from azure.core.credentials import AzureKeyCredential

from azure.storage.blob import BlobServiceClient
from azure.search.documents.indexes import SearchIndexClient
# from vision_chatbot_config import Config
from vision_chatbot_config import Config
import warnings

warnings.filterwarnings("ignore")

# Configuring models
config = Config()

app = Flask(__name__)

# Set up logging
app.logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
app.logger.addHandler(handler)

USER_DATA = {} # Dictionary to store user data
PREV_QUERY="" # Previous query

# Use AzureOpenAIEmbeddings with an Azure account
embeddings = AzureOpenAIEmbeddings(
    azure_deployment=config.openai["embed_model_deployment_name"],
    openai_api_version=config.openai["openai_api_version"],
    azure_endpoint=config.secrets["openai"]["openai_endpoint"],
    api_key=config.secrets["openai"]["openai_api_key"],
)
# Configuring Azure OpenAI credentials
llm = AzureChatOpenAI(
    model=config.openai["model_name"],
    deployment_name=config.openai["model_deployment_name"],
    temperature=config.openai["temperature"],
    openai_api_version=config.openai["openai_api_version"],
    azure_endpoint=config.secrets["openai"]["openai_endpoint"],
    api_key=config.secrets["openai"]["openai_api_key"],
)

from io import BytesIO
def read_csvFile():
    container_name = "test-excel"
    blob_name = "test-questions.xlsx"
    # Use configuration from Key Vault instead of hardcoded credentials
    connection_string = config.secrets["storage"]["connection_string"]
 
    # Create the BlobServiceClient object
    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
   
    # Get a client for the container and the blob
    container_client = blob_service_client.get_container_client(container_name)
    blob_client = container_client.get_blob_client(blob_name)
   
    # Download the blob as bytes
    blob_data = blob_client.download_blob().readall()
   
    # Read the Excel data into a DataFrame using BytesIO
    excel_data = BytesIO(blob_data)
    df = pd.read_excel(excel_data)
   
    return df

@app.route("/visionchatbot", methods=["POST"])
def execute_process():
    """
    Handles the POST request for the Vision Chatbot.
    
    This endpoint is the entry point for the Vision Chatbot. It receives a JSON payload containing the user's question.
    The endpoint then processes the question and generates a SQL query based on the question. It then executes the query on the database and appends the result to an Excel file.
    The endpoint returns a JSON response containing the result of the query, the SQL query generated, and a link to download the Excel file.
    
    :param request: The request body containing the user's question
    :type request: flask.Request
    :return: A JSON response containing the result of the query, the SQL query generated, and a link to download the Excel file
    :rtype: flask.Response
    """
    start_time = time.time()
    app.logger.info("Investigating index...")
    global VECTOR_STORE_COLUMNS, VECTOR_STORE_TABLE, FEW_SHOT_INDEX, BL_INDEX
    
    # Load the index
    credential = AzureKeyCredential(config.secrets["search"]["searchai_api_key"])
    client = SearchIndexClient(endpoint=config.secrets["search"]["searchai_endpoint"], credential=credential)
    index_names = client.list_index_names()
    if config.search["index_table_name"] in index_names or config.search["index_column_name"] in index_names or config.search["few_shot_index_name"] in index_names or config.search["B_logic_index_name"] in index_names:
        VECTOR_STORE_TABLE, VECTOR_STORE_COLUMNS, FEW_SHOT_INDEX, BL_INDEX = load_index()
    else:
        # Create the index
        VECTOR_STORE_TABLE, VECTOR_STORE_COLUMNS, FEW_SHOT_INDEX, BL_INDEX = create_index()

    app.logger.info("Executing new question process...")
    if request.is_json:
        # Get JSON data from the request
        user_email=request.json['emailID']
        query = request.json["question"]
        app.logger.info(f"User Question: {query}")
    folder_name = remove_special_characters(user_email)
    directory_client = create_folder(config.secrets["storage"]["connection_string"], config.storage["AZURE_CONTAINER_NAME"], folder_name)
    # Extract the matched table and column names
    if user_email not in USER_DATA.keys(): # if new user
                app.logger.info(f"This is a user email: {user_email}")
                USER_DATA[user_email] = {'prev_query':''} # initialize user data
    if not os.path.exists('temp'): # create temp folder if not exists to store excel file temporary
            os.mkdir('temp')
            
    rqp, blogic = rephrase_query_prompt(BL_INDEX, query)
    rquery = llm.invoke(rqp).content        
    
    chat_prompt= build_template()
    error_messages = []
    prompts = [chat_prompt]
    max_retries = 5 # maximum number of retries
    retries = 0
    while retries < max_retries: # retry loop
        try:
            # Extract the matched table and column names
            matched_tables_data = matched_table_embeddings(VECTOR_STORE_TABLE,rquery)
            matched_columns_data = matched_column_embeddings(VECTOR_STORE_COLUMNS,rquery)
            matched_fewshot = few_shot_embeddings(FEW_SHOT_INDEX,query)
            request1 = prompts[0].format_prompt(query=rquery, matched_columns=matched_columns_data, \
                                                matched_tables=matched_tables_data, few_shot_examples=matched_fewshot).to_messages()
            #For storing prompts used for query along with context
            # request_prompt = prompts[0].format_prompt(query=rquery, matched_columns=matched_columns_data, \
            #                                     matched_tables=matched_tables_data, few_shot_examples=matched_fewshot).to_string()
            
            exe_start_time = time.time()
            response = llm(request1)
            # Record the end time
            exe_end_time = time.time()
            
            print('-' * 60)
            sql_query = response.content
            print(f"sql_query: {sql_query}")
            print('-' * 60)
            
            # Calculate the execution time
            execution_time = exe_end_time - exe_start_time
            # Print the execution time
            print("Execution time: {:.2f} seconds".format(execution_time))          
            print(f"Tokens used for generating SQL query: {response.response_metadata['token_usage']}")
            
            FORMATTED_SQL = clean_query(sql_query)
            print(f"Generated_SQL Query: {FORMATTED_SQL}")
            
            USER_DATA[user_email]['prev_query']=FORMATTED_SQL
            # Append the SQL query to an Excel file
            append_to_excel(config.storage["AZURE_CONTAINER_NAME"], folder_name, query, rquery, FORMATTED_SQL)
            # Save the result to an Azure Blob Storage    
            table=get_dataFrom_database(FORMATTED_SQL, mapped_columns)
            
            if not table.empty:
                timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
                filename = f'result_{timestamp}.xlsx'
                local_filename=f"temp/{filename}"
                save_table_to_blob(local_filename,table,directory_client,folder_name,config.storage["AZURE_CONTAINER_NAME"])
                # Generate a link to download the file
                file_link = generate_link(filename, folder_name)
                if "count" in FORMATTED_SQL.lower() and table.shape[0]==1:
                     output = {"Message":f"Thanks for your question. There were {table.iloc[0].values[0]} counts pertaining to your query.","status":200,"question":FORMATTED_SQL,"file-link":file_link,"repq": rquery}
                else:
                    output = {"Message":f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query.","status":200,"question":FORMATTED_SQL,"file-link":file_link,"repq": rquery}
                app.logger.info(f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query. \n Generated SQL query: {FORMATTED_SQL} \n\nResult file Link: {file_link}")
                app.logger.info(output)
                break
            else:
                output = {"Message":"No records found! Please give more details.","status":501}
                app.logger.info(output)
                break    
        except Exception as i:
            print(f"Failed generating responses because of wrong sql query. Error: {i}")
            error_messages.append(traceback.format_exc().split("During handling")[0])
            print(f"Error message: {error_messages[0]}")
            print(f"Error message correct: {(error_messages[0].split('[SQL Server]')[1].split('(SQLExecDirectW)')[0])}")
            error_ssms= error_messages[0].split('[SQL Server]')[1].split('(SQLExecDirectW)')[0]
            
            # Evolve the prompt by appending the error message and asking the model to correct it
            prompt = f"""
            Encountered an error: {error_ssms}. 
            To address this, please generate an alternative SQL query response that avoids this specific error. 
            Follow the instructions mentioned above to remediate the error. 

            Modify the below SQL query to resolve the issue:
            {FORMATTED_SQL}
            Ensure the revised SQL query aligns precisely with the requirements outlined in the initial question."""
            
            prompts[0] += prompt
            print(f"length of Prompt: \n {len(prompts)}")
            retries += 1
            print(f'no. of trials: {retries}')
            if retries == max_retries-1:  
                output = {"Message":"Not able to capture results. Please give precise information","status":500,"Error":f"{i}"}
                table = pd.DataFrame()
                app.logger.error("Failed generating responses because of wrong sql query. Error: {}".format(i))
                break
    # Record the end time
    eval_prompt= Eval_build_template()
    request_eval = eval_prompt.format_prompt(question= query, generated_query = FORMATTED_SQL, query_execution_result = table).to_messages()
    eval_response = llm(request_eval)
    eval_content = eval_response.content
    print(f"evaluation result: {eval_content}")
    end_time = time.time()
    print("overall Execution time: {:.2f} seconds".format(end_time - start_time))
    # Calculate the execution time
    overall_time = end_time - start_time
    append_to_excel_on_blob('SQL_logs_with eval_score.xlsx',folder_name, query, rquery, FORMATTED_SQL, str(response.response_metadata['token_usage']), str(output), str(eval_content), execution_time, overall_time)
    return jsonify(output)

@app.route("/followup", methods=["POST"])
def execute_followup_process():
    start_time = time.time()
    app.logger.info("Inside Followup")
    followup_query = request.json["question"]
    user_email=request.json['emailID']
    PREV_QUERY = USER_DATA[user_email]['prev_query'] # get previous query
    folder_name = remove_special_characters(user_email) # sanitize folder name
    directory_client = create_folder(config.secrets["storage"]["connection_string"], config.storage["AZURE_CONTAINER_NAME"], folder_name) # create folder
    app.logger.info(f"This is follow-up question: {followup_query}")
    query = f"Please refer this query or regenerate this query: {PREV_QUERY} based on following/follow-up question {followup_query}." # generate follow-up query
    
    chat_prompt= build_template()
    max_retries = 5 # maximum number of retries
    retries = 0 
    error_messages = []
    prompts = [chat_prompt]
        
    while retries < max_retries: # retry loop
        try:
            # Extract the matched table and column names
            matched_tables_data = matched_table_embeddings(VECTOR_STORE_TABLE,query)
            matched_columns_data = matched_column_embeddings(VECTOR_STORE_COLUMNS,query)
            matched_fewshot = few_shot_embeddings(FEW_SHOT_INDEX,query)
            request1 = prompts[0].format_prompt(query=query, matched_columns=matched_columns_data, \
                                                matched_tables=matched_tables_data, few_shot_examples = matched_fewshot).to_messages()
            #for internal testing purpose
            # request_prompt = prompts[0].format_prompt(query=query, matched_columns=matched_columns_data, \
            #                                     matched_tables=matched_tables_data, few_shot_examples=matched_fewshot).to_string()
            
            # Record the start time
            exe_start_time = time.time()
            response = llm(request1)
            # Record the end time
            exe_end_time = time.time()
            # Calculate the execution time
            execution_time = exe_end_time - exe_start_time
            print("content:",response.content)
            sql_query = response.content
            
            # Print the execution time
            print("Execution time: {:.2f} seconds".format(execution_time))
            
            print(f"Tokens used for generating SQL query: {response.response_metadata['token_usage']}")
            FORMATTED_SQL = clean_query(sql_query)
            
            print(f"Generated_SQL Query: {FORMATTED_SQL}")
            # Append the SQL query to an Excel file
            rquery = None
            append_to_excel(config.storage["AZURE_CONTAINER_NAME"], folder_name, 'Follow-up: '+followup_query, rquery, FORMATTED_SQL)
            
            # Save the result to an Azure Blob Storage    
            table=get_dataFrom_database(FORMATTED_SQL, mapped_columns)
            
            if not table.empty:
                timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
                filename = f'result_{timestamp}.xlsx'
                local_filename=f"temp/{filename}"
                save_table_to_blob(local_filename,table,directory_client,folder_name,config.storage["AZURE_CONTAINER_NAME"])
                # Generate a link to download the file
                file_link = generate_link(filename, folder_name)
                output = {"Message":f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query.","status":200,"question":FORMATTED_SQL,"file-link":file_link}
                app.logger.info(f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query. \n Generated SQL query: {FORMATTED_SQL} \n\nResult file Link: {file_link}")
                
                break
            else:
                output = {"Message":"No records found! Please give more details.","status":501}
                app.logger.info(output)
                break
        except Exception as i:
            print(f"Failed generating responses because of wrong sql query. Error: {i}")
            error_messages.append(traceback.format_exc().split("During handling")[0])
            print(f"Error message: {error_messages[0]}")
            print(f"Error message correct: {(error_messages[0].split('[SQL Server]')[1].split('(SQLExecDirectW)')[0])}")
            error_ssms= error_messages[0].split('[SQL Server]')[1].split('(SQLExecDirectW)')[0]
            
            # Evolve the prompt by appending the error message and asking the model to correct it
            prompt = f"""
            Encountered an error: {error_ssms}. 
            To address this, please generate an alternative SQL query response that avoids this specific error. 
            Follow the instructions mentioned above to remediate the error. 

            Modify the below SQL query to resolve the issue:
            {FORMATTED_SQL}
            Ensure the revised SQL query aligns precisely with the requirements outlined in the initial question."""

            # add the prompt to the list of prompts
            prompts[0] += prompt
            print(f"length of Prompt: \n {len(prompts)}")
            retries += 1
            print(f'no. of trials: {retries}')
            if retries == max_retries-1:  
                output = {"Message":"Not able to capture results. Please give precise information","status":500,"Error":f"{i}"}
                app.logger.error("Failed generating responses because of wrong sql query. Error: {}".format(i))
                break
    # Record the end time
    end_time = time.time()
    print("overall Execution time: {:.2f} seconds".format(end_time - start_time))
    overall_time = end_time - start_time
    rquery = None
    append_to_excel_on_blob('SQL_logs.xlsx',folder_name, query, rquery, FORMATTED_SQL, str(response.response_metadata['token_usage']), str(output), config.prompt_template_version, execution_time, overall_time)
    return jsonify(output)


@app.route("/visionchatbot/excel", methods=["POST"])
def testExcel():
    start_time = time.time()
    df = read_csvFile()
    app.logger.info("Investigating index...")
    global VECTOR_STORE_COLUMNS, VECTOR_STORE_TABLE, FEW_SHOT_INDEX, BL_INDEX
    
    # Load the index
    credential = AzureKeyCredential(config.secrets["search"]["searchai_api_key"])
    client = SearchIndexClient(endpoint=config.secrets["search"]["searchai_endpoint"], credential=credential)
    index_names = client.list_index_names()
    if config.search["index_table_name"] in index_names or config.search["index_column_name"] in index_names or config.search["few_shot_index_name"] in index_names or config.search["B_logic_index_name"] in index_names:
        VECTOR_STORE_TABLE, VECTOR_STORE_COLUMNS, FEW_SHOT_INDEX, BL_INDEX = load_index()
    else:
        # Create the index
        VECTOR_STORE_TABLE, VECTOR_STORE_COLUMNS, FEW_SHOT_INDEX, BL_INDEX = create_index()

    app.logger.info("Executing new question process...")
    if request.is_json:
        # Get JSON data from the request
        user_email=request.json['emailID']
    questions = df['questions'].tolist() 
    for query in questions: 
        app.logger.info(f"User Question: {query}")
        folder_name = remove_special_characters(user_email)
        directory_client = create_folder(config.secrets["storage"]["connection_string"], config.storage["AZURE_CONTAINER_NAME"], folder_name)
        # Extract the matched table and column names
        if user_email not in USER_DATA.keys(): # if new user
                    app.logger.info(f"This is a user email: {user_email}")
                    USER_DATA[user_email] = {'prev_query':''} # initialize user data
        if not os.path.exists('temp'): # create temp folder if not exists to store excel file temporary
                os.mkdir('temp')
                
        rqp, blogic = rephrase_query_prompt(BL_INDEX, query)
        rquery = llm.invoke(rqp).content        
        
        chat_prompt= build_template()
        error_messages = []
        prompts = [chat_prompt]
        max_retries = 5 # maximum number of retries
        retries = 0
        while retries < max_retries: # retry loop
            try:
                # Extract the matched table and column names
                matched_tables_data = matched_table_embeddings(VECTOR_STORE_TABLE,rquery)
                matched_columns_data = matched_column_embeddings(VECTOR_STORE_COLUMNS,rquery)
                matched_fewshot = few_shot_embeddings(FEW_SHOT_INDEX,query)
                request1 = prompts[0].format_prompt(query=rquery, matched_columns=matched_columns_data, \
                                                    matched_tables=matched_tables_data, few_shot_examples=matched_fewshot).to_messages()
               
                exe_start_time = time.time()
                response = llm(request1)
                # Record the end time
                exe_end_time = time.time()
                sql_query = response.content
                
                # Calculate the execution time
                execution_time = exe_end_time - exe_start_time
                FORMATTED_SQL = clean_query(sql_query)
                USER_DATA[user_email]['prev_query']=FORMATTED_SQL

                # Append the SQL query to an Excel file
                append_to_excel(config.storage["AZURE_CONTAINER_NAME"], folder_name, query, rquery, FORMATTED_SQL)

                # Save the result to an Azure Blob Storage    
                table=get_dataFrom_database(FORMATTED_SQL, mapped_columns)
                
                if not table.empty:
                    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
                    filename = f'result_{timestamp}.xlsx'
                    local_filename=f"temp/{filename}"
                    save_table_to_blob(local_filename,table,directory_client,folder_name,config.storage["AZURE_CONTAINER_NAME"])
                    
                    # Generate a link to download the file
                    file_link = generate_link(filename, folder_name)
                    if "count" in FORMATTED_SQL.lower() and table.shape[0]==1:
                        output = {"Message":f"Thanks for your question. There were {table.iloc[0].values[0]} counts pertaining to your query.","status":200,"question":FORMATTED_SQL,"file-link":file_link,"repq": rquery}
                    else:
                        output = {"Message":f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query.","status":200,"question":FORMATTED_SQL,"file-link":file_link,"repq": rquery}
                    app.logger.info(f"Thanks for your question. There were {len(table)} records found in the Vision DB pertaining to your query. \n Generated SQL query: {FORMATTED_SQL} \n\nResult file Link: {file_link}")
                    app.logger.info(output)
                    break
                else:
                    output = {"Message":"No records found! Please give more details.","status":501}
                    app.logger.info(output)
                    break    
            except Exception as i:
                error_messages.append(traceback.format_exc().split("During handling")[0])
                error_ssms= error_messages[0].split('[SQL Server]')[1].split('(SQLExecDirectW)')[0]
                
                # Evolve the prompt by appending the error message and asking the model to correct it
                prompt = f"""
                Encountered an error: {error_ssms}. 
                To address this, please generate an alternative SQL query response that avoids this specific error. 
                Follow the instructions mentioned above to remediate the error. 

                Modify the below SQL query to resolve the issue:
                {FORMATTED_SQL}
                Ensure the revised SQL query aligns precisely with the requirements outlined in the initial question."""
                
                prompts[0] += prompt
                retries += 1
                if retries == max_retries-1:  
                    output = {"Message":"Not able to capture results. Please give precise information","status":500,"Error":f"{i}"}
                    app.logger.error("Failed generating responses because of wrong sql query. Error: {}".format(i))
                    break
    
            # Record the end time
            end_time = time.time()
            # Calculate the execution time
            overall_time = end_time - start_time
            append_to_excel_on_blob('SQL_logs1.xlsx',folder_name, query, rquery, FORMATTED_SQL, str(response.response_metadata['token_usage']), str(output), execution_time, overall_time)
            # append_to_excel_locally('SQL_logs.xlsx',folder_name, query, rquery, FORMATTED_SQL, str(response.response_metadata['token_usage']), execution_time, overall_time)    
    return jsonify(output)

if __name__ == "__main__":
    app.run(debug = True)