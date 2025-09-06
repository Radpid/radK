import os
import json
import aiohttp
import xmltodict
import subprocess
import tempfile
import asyncio
from pathlib import Path
from datetime import datetime, timedelta
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)

SYNEDRA_BASE_URL = settings.synedra_base_url
DOCUMENT_FOLDER = settings.document_folder


def create_date_range_string(delta_years: int = 10):
    """Create a date range string for Synedra queries."""
    today = datetime.today()
    start_date = today - timedelta(days=delta_years * 365)
    date_range_string = (
        f"{start_date.strftime('%Y-%m-%d')};{today.strftime('%Y-%m-%d')}"
    )
    return date_range_string


def create_file_path(file_id: str, piz: str) -> Path:
    """Create a file path for storing Synedra documents."""
    target_dir = Path(DOCUMENT_FOLDER) / "synedra" / piz
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{piz}_{file_id}.pdf"
    file_path = target_dir / filename

    return file_path


async def create_session_cookie(username: str, password: str, user_function: str = "RAD RDia - Standard Lesen"):
    """Create a session cookie for Synedra authentication."""
    headers = {"Content-Type": "application/json"}
    login_info = {
        "username": username,
        "password": password,
        "userFunction": user_function,
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{SYNEDRA_BASE_URL}/session",
            headers=headers,
            data=json.dumps(login_info),
            ssl=False,
        ) as response:
            if response.status in [200, 201]:
                cookies = response.cookies
                aim_session_cookie = cookies.get("aim-session-cookie")
                if aim_session_cookie:
                    return {"aim-session-cookie": aim_session_cookie.value}
            return None


async def info_session(cookies):
    """Get current session information."""
    headers = {"Accept": "application/xml"}
    async with aiohttp.ClientSession(cookies=cookies) as session:
        async with session.get(
            f"{SYNEDRA_BASE_URL}/session/current", headers=headers, ssl=False
        ) as response:
            return response


async def delete_session(cookies):
    """Delete current session."""
    async with aiohttp.ClientSession(cookies=cookies) as session:
        async with session.delete(f"{SYNEDRA_BASE_URL}/session/current", ssl=False) as response:
            return response


async def get_document_ids_by_piz(cookies, piz):
    """Get document IDs for a specific PIZ."""
    headers = {"Accept": "application/xml"}
    params = {
        "patient_id": piz,
        "document_is_deleted": 0,
        "document_type_fk": "GENERIC_CONTAINER",
        #"document_class_code_value": "Arztbriefe/Berichte - allg.",
        "document_class_fk": [114, 115, 116, 123,124,125, 129,130,131,132,133,134,135, 136,137,161,167, 170, 171, 172, 180,181, 182,187,209,211],
        "document_class_coding_scheme": "MEDUNA",
        "document_created_when": create_date_range_string(),
        "sortProperty": "document_created_when",
        "sortOrder": "DESC",
    }

    async with aiohttp.ClientSession(cookies=cookies) as session:
        async with session.get(
            f"{SYNEDRA_BASE_URL}/document.xml", headers=headers, params=params, ssl=False
        ) as response:
            if response.status == 200:
                content = await response.text()
                result = xmltodict.parse(content)
                document_id = result["results"].get("result", [])
                if not isinstance(document_id, list):
                    document_id = [document_id]
                return document_id
            return []


async def get_file_id_by_document_id(document_id: str, cookie: dict) -> str:
    """Fetch file ID associated with a given document ID from the Synedra API."""
    headers = {"Accept": "application/xml"}
    params = {
        "generic_container_fk": str(document_id),
        "is_deleted": "0",
    }

    url = f"{SYNEDRA_BASE_URL}/file.xml"

    try:
        async with aiohttp.ClientSession(cookies=cookie) as session:
            async with session.get(url, headers=headers, params=params, ssl=False) as response:
                if response.status == 200:
                    content = await response.text()

                    try:
                        result = xmltodict.parse(content)
                        raw_files = result["results"].get("result", [])
                        if not isinstance(raw_files, list):
                            raw_files = [raw_files]

                        file_ids = [
                            {
                                "file_id": str(file.get("id", "")),
                                "file_name": file.get("name", "Unknown File Name"),
                            }
                            for file in raw_files
                        ]

                        return file_ids[0]["file_id"]
                    except Exception as parse_error:
                        raise ValueError(f"Failed to parse XML response: {str(parse_error)}")
                else:
                    error_detail = await response.text()
                    raise ValueError(f"Failed to fetch file IDs: {error_detail}")
    except aiohttp.ClientError as client_error:
        raise ValueError(f"Network error occurred: {str(client_error)}")
    except Exception as e:
        raise ValueError(f"An unexpected error occurred: {str(e)}")


async def download_document_file(file_id: str, file_path: Path, cookie: dict) -> dict:
    """Download a document file from Synedra and convert to PDF if needed."""
    headers = {"Accept": "application/octet-stream"}
    url = f"{SYNEDRA_BASE_URL}/file/{file_id}.download"

    try:
        async with aiohttp.ClientSession(cookies=cookie) as session:
            async with session.get(url, headers=headers, ssl=False) as response:
                if response.status == 200:
                    # Ensure directory exists
                    file_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Get file content
                    file_content = await response.read()
                    
                    # Determine file type - first check file path, then content as fallback
                    file_extension = file_path.suffix.lower() if file_path.suffix else None
                    if not file_extension:
                        file_extension = get_file_extension_from_content(file_content)
                        logger.info(f"Detected file type from content: {file_extension} for file {file_id}")
                    else:
                        logger.info(f"Using file extension from path: {file_extension} for file {file_id}")
                    
                    # Handle different file types
                    if file_extension == ".pdf":
                        # Original PDF handling
                        if not file_content.startswith(b"%PDF"):
                            logger.warning(f"File {file_id} is not a valid PDF")
                            return {
                                "success": False,
                                "file_path": None,
                                "error": "The downloaded file is not a valid PDF"
                            }
                        
                        try:
                            with open(file_path, "wb") as f:
                                f.write(file_content)
                            logger.info(f"✅ Saved PDF file {file_id} to {file_path}")
                        except Exception as e:
                            logger.error(f"❌ Failed to save PDF file {file_id}: {e}", exc_info=True)
                            return {
                                "success": False,
                                "file_path": None,
                                "error": f"Failed to save PDF file: {str(e)}"
                            }
                            
                    elif file_extension in [".docx", ".doc", ".rtf", ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".ods", ".odp"]:
                        # Convert Word/RTF documents to PDF
                        try:
                            # Create a temporary file with the original extension
                            with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
                                temp_file.write(file_content)
                                temp_file.flush()
                                temp_input_path = temp_file.name
                            
                            # Convert to PDF
                            if await convert_to_pdf_async(temp_input_path, str(file_path)):
                                logger.info(f"✅ Converted and saved {file_extension} file {file_id} to PDF at {file_path}")
                            else:
                                # Clean up temp file
                                os.unlink(temp_input_path)
                                return {
                                    "success": False,
                                    "file_path": None,
                                    "error": f"Failed to convert {file_extension} file to PDF"
                                }
                            
                            # Clean up temp file
                            os.unlink(temp_input_path)
                            
                        except Exception as e:
                            logger.error(f"❌ Failed to convert {file_extension} file {file_id}: {e}", exc_info=True)
                            return {
                                "success": False,
                                "file_path": None,
                                "error": f"Failed to convert {file_extension} file: {str(e)}"
                            }
                    else:
                        logger.warning(f"Unsupported file type {file_extension} for file {file_id}")
                        return {
                            "success": False,
                            "file_path": None,
                            "error": f"Unsupported file type: {file_extension}"
                        }

                    logger.info(f"Document downloaded and saved at: {file_path}")
                    
                    return {
                        "success": True,
                        "file_path": str(file_path),
                        "file_size": file_path.stat().st_size
                    }
                elif response.status == 403:
                    return {
                        "success": False,
                        "error": "File not accessible (403 Forbidden)"
                    }
                else:
                    error_detail = await response.text()
                    return {
                        "success": False,
                        "error": f"Failed to download file. Status code: {response.status}"
                    }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error downloading document {file_id}: {str(e)}"
        }


async def convert_to_pdf_async(input_file_path: str, output_file_path: str) -> bool:
    """
    Convert a document to PDF using LibreOffice (async version).
    
    Args:
        input_file_path: Path to the input document
        output_file_path: Path where the PDF should be saved
        
    Returns:
        bool: True if conversion was successful, False otherwise
    """
    
    try:
        # Create output directory if it doesn't exist
        output_dir = os.path.dirname(output_file_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # Use LibreOffice to convert the document to PDF
        cmd = [
            'libreoffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', output_dir,
            input_file_path
        ]
        
        logger.info(f"Converting {input_file_path} to PDF using LibreOffice (async)...")
        
        # Create async subprocess
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        try:
            # Wait for completion with timeout
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300)  # 5 minute timeout
            
            if process.returncode == 0:
                # LibreOffice saves the PDF with the same name but .pdf extension
                expected_pdf_path = os.path.join(output_dir, os.path.splitext(os.path.basename(input_file_path))[0] + '.pdf')
                
                # If the expected path doesn't match the desired output path, rename it
                if expected_pdf_path != output_file_path and os.path.exists(expected_pdf_path):
                    os.rename(expected_pdf_path, output_file_path)
                    logger.info(f"✅ Successfully converted and saved to {output_file_path}")
                elif os.path.exists(expected_pdf_path):
                    logger.info(f"✅ Successfully converted and saved to {expected_pdf_path}")
                else:
                    logger.error(f"❌ Conversion failed: Expected PDF not found at {expected_pdf_path}")
                    return False
                    
                return True
            else:
                stderr_text = stderr.decode('utf-8') if stderr else "Unknown error"
                logger.error(f"❌ LibreOffice conversion failed: {stderr_text}")
                return False
                
        except asyncio.TimeoutExpired:
            logger.error(f"❌ Conversion timed out for {input_file_path}")
            # Kill the process if it's still running
            if process.returncode is None:
                process.kill()
                try:
                    await process.wait()
                except:
                    pass
            return False
            
    except Exception as e:
        logger.error(f"❌ Error during conversion: {e}")
        return False


def convert_to_pdf(input_file_path: str, output_file_path: str) -> bool:
    """
    Convert a document to PDF using LibreOffice (synchronous version).
    
    Args:
        input_file_path: Path to the input document
        output_file_path: Path where the PDF should be saved
        
    Returns:
        bool: True if conversion was successful, False otherwise
    """
    try:
        # Create output directory if it doesn't exist
        output_dir = os.path.dirname(output_file_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # Use LibreOffice to convert the document to PDF
        cmd = [
            'libreoffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', output_dir,
            input_file_path
        ]
        
        logger.info(f"Converting {input_file_path} to PDF using LibreOffice...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)  # 5 minute timeout
        
        if result.returncode == 0:
            # LibreOffice saves the PDF with the same name but .pdf extension
            expected_pdf_path = os.path.join(output_dir, os.path.splitext(os.path.basename(input_file_path))[0] + '.pdf')
            
            # If the expected path doesn't match the desired output path, rename it
            if expected_pdf_path != output_file_path and os.path.exists(expected_pdf_path):
                os.rename(expected_pdf_path, output_file_path)
                logger.info(f"✅ Successfully converted and saved to {output_file_path}")
            elif os.path.exists(expected_pdf_path):
                logger.info(f"✅ Successfully converted and saved to {expected_pdf_path}")
            else:
                logger.error(f"❌ Conversion failed: Expected PDF not found at {expected_pdf_path}")
                return False
                
            return True
        else:
            logger.error(f"❌ LibreOffice conversion failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"❌ Conversion timed out for {input_file_path}")
        return False
    except Exception as e:
        logger.error(f"❌ Error during conversion: {e}")
        return False


def get_file_extension_from_content(content: bytes) -> str:
    """
    Determine file extension based on file content/magic bytes.
    
    Args:
        content: File content as bytes
        
    Returns:
        str: File extension (including dot)
    """
    # Check for PDF
    if content.startswith(b"%PDF"):
        return ".pdf"
    
    # Check for DOCX (ZIP-based format)
    if content.startswith(b"PK\x03\x04"):
        return ".docx"
    
    # Check for RTF
    if content.startswith(b"{\\rtf"):
        return ".rtf"
    
    # Check for DOC (OLE format)
    if content.startswith(b"\xd0\xcf\x11\xe0"):
        return ".doc"
    
    # Default to unknown
    return ".unknown"