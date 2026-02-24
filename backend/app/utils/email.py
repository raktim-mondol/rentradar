"""
Email utility functions.
"""
import logging
from email.utils import formataddr
from typing import Any

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_email(
    to_email: str,
    to_name: str | None = None,
    subject: str = "",
    html_content: str = "",
    text_content: str = "",
) -> bool:
    """
    Send an email using SendGrid.

    Args:
        to_email: Recipient email address
        to_name: Optional recipient name
        subject: Email subject
        html_content: HTML email content
        text_content: Plain text email content

    Returns:
        True if email was sent successfully, False otherwise
    """
    if not settings.sendgrid_api_key:
        logger.warning("SendGrid API key not configured, skipping email send")
        return False

    try:
        sg = SendGridAPIClient(api_key=settings.sendgrid_api_key)

        from_email = settings.sendgrid_from_email
        from_name = settings.app_name

        message = Mail(
            from_email=formataddr((from_name, from_email)),
            to_emails=formataddr((to_name, to_email)) if to_name else to_email,
            subject=subject,
            plain_text_content=text_content,
            html_content=html_content,
        )

        response = sg.send(message)

        if response.status_code in [200, 201, 202]:
            logger.info(f"Email sent successfully to {to_email}")
            return True
        else:
            logger.warning(f"SendGrid returned status {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return False


async def send_verification_email(
    to_email: str,
    to_name: str | None,
    verification_url: str,
) -> bool:
    """
    Send email verification email.

    Args:
        to_email: Recipient email address
        to_name: Optional recipient name
        verification_url: Verification URL

    Returns:
        True if email was sent successfully
    """
    html_content = f"""
    <html>
    <body>
        <h2>Verify your email address</h2>
        <p>Thank you for signing up for {settings.app_name}!</p>
        <p>Please click the button below to verify your email address:</p>
        <p><a href="{verification_url}" style="background-color: #4CAF50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Verify Email</a></p>
        <p>Or copy and paste this link into your browser:</p>
        <p>{verification_url}</p>
        <p>This link will expire in 24 hours.</p>
        <p>If you didn't create an account, please ignore this email.</p>
    </body>
    </html>
    """

    text_content = f"""
    Verify your email address

    Thank you for signing up for {settings.app_name}!

    Please visit the following link to verify your email address:
    {verification_url}

    This link will expire in 24 hours.

    If you didn't create an account, please ignore this email.
    """

    return await send_email(
        to_email=to_email,
        to_name=to_name,
        subject=f"Verify your email - {settings.app_name}",
        html_content=html_content,
        text_content=text_content,
    )


async def send_password_reset_email(
    to_email: str,
    to_name: str | None,
    reset_url: str,
) -> bool:
    """
    Send password reset email.

    Args:
        to_email: Recipient email address
        to_name: Optional recipient name
        reset_url: Password reset URL

    Returns:
        True if email was sent successfully
    """
    html_content = f"""
    <html>
    <body>
        <h2>Reset your password</h2>
        <p>We received a request to reset your password for your {settings.app_name} account.</p>
        <p>Click the button below to reset your password:</p>
        <p><a href="{reset_url}" style="background-color: #4CAF50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Reset Password</a></p>
        <p>Or copy and paste this link into your browser:</p>
        <p>{reset_url}</p>
        <p>This link will expire in 1 hour.</p>
        <p>If you didn't request a password reset, please ignore this email.</p>
    </body>
    </html>
    """

    text_content = f"""
    Reset your password

    We received a request to reset your password for your {settings.app_name} account.

    Visit the following link to reset your password:
    {reset_url}

    This link will expire in 1 hour.

    If you didn't request a password reset, please ignore this email.
    """

    return await send_email(
        to_email=to_email,
        to_name=to_name,
        subject=f"Reset your password - {settings.app_name}",
        html_content=html_content,
        text_content=text_content,
    )
