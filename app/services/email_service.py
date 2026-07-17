import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from loguru import logger
from core.config import settings


def send_otp_email(to_email: str, otp: str, full_name: str) -> None:
    """
    Sends a 6-digit OTP to the given email address via Zoho SMTP.
    """
    subject = "Your Eterno Verification OTP"

    html_body = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Verify your Eterno account</title>
</head>
<body style="margin:0;padding:0;background-color:#0d0d1a;font-family:'Segoe UI',Arial,sans-serif;">

  <!-- Wrapper -->
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0d0d1a;padding:40px 0;">
    <tr>
      <td align="center">
        <table width="560" cellpadding="0" cellspacing="0"
               style="max-width:560px;width:100%;border-radius:16px;overflow:hidden;
                      box-shadow:0 8px 40px rgba(108,99,255,0.25);">

          <!-- ── HERO HEADER ── -->
          <tr>
            <td style="background:linear-gradient(135deg,#6c63ff 0%,#3b82f6 60%,#06b6d4 100%);
                        padding:48px 40px 36px;text-align:center;">
              <!-- Logo wordmark -->
              <div style="display:inline-block;margin-bottom:20px;">
                <span style="font-size:32px;font-weight:800;color:#ffffff;
                             letter-spacing:-1px;text-shadow:0 2px 12px rgba(0,0,0,0.25);">
                  ⚡ Eterno
                </span>
              </div>
              <h1 style="margin:0 0 8px;font-size:26px;font-weight:700;color:#ffffff;
                          line-height:1.3;text-shadow:0 1px 6px rgba(0,0,0,0.2);">
                Welcome aboard, {full_name}!
              </h1>
              <p style="margin:0;font-size:15px;color:rgba(255,255,255,0.85);line-height:1.6;">
                You're one step away from joining the <strong>VCE Developer community</strong>.
              </p>
            </td>
          </tr>

          <!-- ── BODY ── -->
          <tr>
            <td style="background:#12122a;padding:40px;">

              <!-- Intro text -->
              <p style="margin:0 0 24px;font-size:15px;color:#cbd5e1;line-height:1.7;">
                Hey <strong style="color:#e2e8f0;">{full_name}</strong> 👋<br><br>
                We received a request to verify your email address for your Eterno account.
                Use the OTP below to complete your registration. This code is valid for
                <strong style="color:#a78bfa;">5 minutes</strong> — don't share it with anyone.
              </p>

              <!-- OTP Box -->
              <table width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 32px;">
                <tr>
                  <td align="center">
                    <div style="display:inline-block;background:linear-gradient(135deg,#1e1b4b,#1e3a5f);
                                border:1px solid rgba(108,99,255,0.4);border-radius:12px;
                                padding:28px 48px;text-align:center;
                                box-shadow:0 4px 24px rgba(108,99,255,0.2);">
                      <p style="margin:0 0 8px;font-size:12px;font-weight:600;
                                 color:#94a3b8;letter-spacing:3px;text-transform:uppercase;">
                        Your Verification Code
                      </p>
                      <p style="margin:0;font-size:48px;font-weight:800;letter-spacing:12px;
                                 color:#a78bfa;line-height:1.1;
                                 text-shadow:0 0 20px rgba(167,139,250,0.5);">
                        {otp}
                      </p>
                    </div>
                  </td>
                </tr>
              </table>

              <!-- What Eterno offers -->
              <table width="100%" cellpadding="0" cellspacing="0"
                     style="background:#0d0d1a;border-radius:10px;border:1px solid rgba(255,255,255,0.07);
                            margin-bottom:32px;">
                <tr>
                  <td style="padding:20px 24px;">
                    <p style="margin:0 0 14px;font-size:13px;font-weight:700;color:#64748b;
                               letter-spacing:2px;text-transform:uppercase;">
                      What is Eterno?
                    </p>
                    <table width="100%" cellpadding="0" cellspacing="0">
                      <tr>
                        <td style="padding:6px 0;font-size:14px;color:#94a3b8;">
                          🏆&nbsp; Track your <strong style="color:#e2e8f0;">contest history</strong> across Codeforces, LeetCode, CodeChef &amp; AtCoder
                        </td>
                      </tr>
                      <tr>
                        <td style="padding:6px 0;font-size:14px;color:#94a3b8;">
                          📊&nbsp; View your <strong style="color:#e2e8f0;">developer score</strong> and coding streaks
                        </td>
                      </tr>
                      <tr>
                        <td style="padding:6px 0;font-size:14px;color:#94a3b8;">
                          🎯&nbsp; Stay updated on <strong style="color:#e2e8f0;">upcoming contests</strong> with live sync
                        </td>
                      </tr>
                      <tr>
                        <td style="padding:6px 0;font-size:14px;color:#94a3b8;">
                          🎓&nbsp; Built exclusively for <strong style="color:#e2e8f0;">aspiring  students</strong>
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
              </table>

              <!-- Security note -->
              <p style="margin:0;font-size:13px;color:#475569;line-height:1.7;
                         border-top:1px solid rgba(255,255,255,0.06);padding-top:24px;">
                🔒 If you did not request this verification, you can safely ignore this email.
                Your account will not be created without entering the OTP.
              </p>

            </td>
          </tr>

          <!-- ── FOOTER ── -->
          <tr>
            <td style="background:#0a0a18;padding:24px 40px;text-align:center;
                        border-top:1px solid rgba(255,255,255,0.05);">
              <p style="margin:0 0 6px;font-size:13px;color:#334155;">
                © 2026 Eterno &nbsp;·&nbsp; leeto
              </p>
              <p style="margin:0;font-size:12px;color:#1e293b;">
                valyrian minds
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM_EMAIL, to_email, msg.as_string())
        logger.info(f"OTP email sent successfully to {to_email}")
    except Exception as e:
        logger.error(f"Failed to send OTP email to {to_email}: {e}")
        raise RuntimeError(f"Email delivery failed: {e}")


def send_password_reset_email(to_email: str, otp: str, full_name: str) -> None:
    """
    Sends a password reset OTP email via Zoho SMTP.
    """
    subject = "Reset Your Eterno Password"

    html_body = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Reset your Eterno password</title>
</head>
<body style="margin:0;padding:0;background-color:#0d0d1a;font-family:'Segoe UI',Arial,sans-serif;">

  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0d0d1a;padding:40px 0;">
    <tr>
      <td align="center">
        <table width="560" cellpadding="0" cellspacing="0"
               style="max-width:560px;width:100%;border-radius:16px;overflow:hidden;
                      box-shadow:0 8px 40px rgba(239,68,68,0.2);">

          <!-- HERO -->
          <tr>
            <td style="background:linear-gradient(135deg,#7f1d1d 0%,#dc2626 50%,#f97316 100%);
                        padding:48px 40px 36px;text-align:center;">
              <div style="display:inline-block;margin-bottom:16px;">
                <span style="font-size:32px;font-weight:800;color:#ffffff;letter-spacing:-1px;
                             text-shadow:0 2px 12px rgba(0,0,0,0.3);">
                  ⚡ Eterno
                </span>
              </div>
              <h1 style="margin:0 0 8px;font-size:24px;font-weight:700;color:#ffffff;line-height:1.3;">
                Password Reset Request
              </h1>
              <p style="margin:0;font-size:15px;color:rgba(255,255,255,0.85);line-height:1.6;">
                We received a request to reset your Eterno account password.
              </p>
            </td>
          </tr>

          <!-- BODY -->
          <tr>
            <td style="background:#12122a;padding:40px;">

              <p style="margin:0 0 24px;font-size:15px;color:#cbd5e1;line-height:1.7;">
                Hey <strong style="color:#e2e8f0;">{full_name}</strong> 👋<br><br>
                Use the OTP below to reset your password. This code is valid for
                <strong style="color:#f87171;">5 minutes</strong>.
                If you didn't request this, you can safely ignore this email —
                your password will not change.
              </p>

              <!-- OTP Box -->
              <table width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 32px;">
                <tr>
                  <td align="center">
                    <div style="display:inline-block;
                                background:linear-gradient(135deg,#450a0a,#3b1515);
                                border:1px solid rgba(239,68,68,0.4);border-radius:12px;
                                padding:28px 48px;text-align:center;
                                box-shadow:0 4px 24px rgba(239,68,68,0.15);">
                      <p style="margin:0 0 8px;font-size:12px;font-weight:600;
                                 color:#94a3b8;letter-spacing:3px;text-transform:uppercase;">
                        Password Reset Code
                      </p>
                      <p style="margin:0;font-size:48px;font-weight:800;letter-spacing:12px;
                                 color:#f87171;line-height:1.1;
                                 text-shadow:0 0 20px rgba(248,113,113,0.4);">
                        {otp}
                      </p>
                    </div>
                  </td>
                </tr>
              </table>

              <!-- Warning box -->
              <table width="100%" cellpadding="0" cellspacing="0"
                     style="background:#1c0a0a;border-radius:10px;
                            border:1px solid rgba(239,68,68,0.2);margin-bottom:24px;">
                <tr>
                  <td style="padding:16px 20px;font-size:13px;color:#fca5a5;line-height:1.6;">
                    ⚠️ &nbsp;<strong>Security tip:</strong> Eterno staff will never ask for
                    your OTP. Do not share this code with anyone.
                  </td>
                </tr>
              </table>

              <p style="margin:0;font-size:13px;color:#475569;line-height:1.7;
                         border-top:1px solid rgba(255,255,255,0.06);padding-top:24px;">
                If you did not request a password reset, your account is still secure.
                No action is required.
              </p>

            </td>
          </tr>

          <!-- FOOTER -->
          <tr>
            <td style="background:#0a0a18;padding:24px 40px;text-align:center;
                        border-top:1px solid rgba(255,255,255,0.05);">
              <p style="margin:0 0 6px;font-size:13px;color:#334155;">
                © 2026 Eterno &nbsp;·&nbsp; leeto
              </p>
              <p style="margin:0;font-size:12px;color:#1e293b;">
                valyrian minds
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM_EMAIL, to_email, msg.as_string())
        logger.info(f"Password reset email sent successfully to {to_email}")
    except Exception as e:
        logger.error(f"Failed to send password reset email to {to_email}: {e}")
        raise RuntimeError(f"Email delivery failed: {e}")

