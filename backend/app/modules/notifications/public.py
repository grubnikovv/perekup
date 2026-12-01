from app.core.config import get_settings
from app.modules.notifications.email import OutgoingEmail, send_email


def _link(path: str) -> str:
    return get_settings().app_base_url.rstrip("/") + path


def send_verification_email(to: str, token: str) -> None:
    send_email(
        OutgoingEmail(
            to=to,
            subject="PEREKUP.RF — подтвердите email",
            text=(
                "Здравствуйте!\n\nДля завершения регистрации перейдите по ссылке:\n"
                f"{_link('/verify-email?token=' + token)}\n\n"
                "Если вы не регистрировались, просто проигнорируйте это письмо."
            ),
        )
    )


def send_password_reset_email(to: str, token: str) -> None:
    send_email(
        OutgoingEmail(
            to=to,
            subject="PEREKUP.RF — сброс пароля",
            text=(
                "Чтобы задать новый пароль, перейдите по ссылке (действует 1 час):\n"
                f"{_link('/reset-password?token=' + token)}\n\n"
                "Если вы не запрашивали сброс, проигнорируйте письмо."
            ),
        )
    )


def send_invite_email(to: str, organization_name: str, token: str) -> None:
    send_email(
        OutgoingEmail(
            to=to,
            subject=f"PEREKUP.RF — приглашение в «{organization_name}»",
            text=(
                f"Вас пригласили в команду «{organization_name}» на PEREKUP.RF.\n"
                f"Принять приглашение: {_link('/invites/accept?token=' + token)}"
            ),
        )
    )
