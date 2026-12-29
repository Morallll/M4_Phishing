
import re
import unicodedata


def normalize_text(text):
    """
    Chuyen van ban ve chu thuong,
    bo dau tieng Viet de kiem tra tu khoa.
    """
    text = str(text).lower()

    text = unicodedata.normalize("NFD", text)

    text = "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )

    text = text.replace("đ", "d")

    return text


def extract_indicators(email_text):
    """
    Trich xuat toi da 3 dau hieu dang ngo
    dua tren noi dung email.
    """

    text = normalize_text(email_text)

    indicators = []

    # 1. Yeu cau thong tin tai khoan
    account_patterns = [
        r"xac minh tai khoan",
        r"cap nhat tai khoan",
        r"mat khau",
        r"ma otp",
        r"ma xac thuc",
        r"cung cap thong tin dang nhap",
        r"tai khoan bi khoa",
        r"nhap thong tin tai khoan"
    ]

    if any(re.search(p, text) for p in account_patterns):
        indicators.append(
            "Email yeu cau xac minh hoac cung cap thong tin tai khoan."
        )

    # 2. Tao ap luc thoi gian
    urgency_patterns = [
        r"ngay lap tuc",
        r"han cuoi",
        r"trong \d+ phut",
        r"trong \d+ gio",
        r"se bi khoa",
        r"se bi huy",
        r"khong thuc hien.*se bi"
    ]

    if any(re.search(p, text) for p in urgency_patterns):
        indicators.append(
            "Email su dung ngon ngu thuc giuc hoac de doa khoa/huy tai khoan."
        )

    # 3. Duong dan trong email
    url_patterns = [
        r"https?://",
        r"www\.",
        r"bit\.ly",
        r"tinyurl\.com",
        r"t\.co/"
    ]

    if any(re.search(p, text) for p in url_patterns):
        indicators.append(
            "Email co chua duong dan ben ngoai, can kiem tra dia chi dich."
        )

    # 4. Yeu cau giao dich tai chinh
    payment_patterns = [
        r"chuyen khoan",
        r"nop tien",
        r"thanh toan",
        r"phi ho so",
        r"nhan tien",
        r"hoan tien",
        r"dong hoc phi"
    ]

    if any(re.search(p, text) for p in payment_patterns):
        indicators.append(
            "Email de cap den yeu cau thanh toan hoac giao dich tai chinh."
        )

    # 5. Tep dinh kem co duoi dang nguy hiem
    attachment_patterns = [
        r"\.exe\b",
        r"\.bat\b",
        r"\.scr\b",
        r"\.js\b",
        r"\.vbs\b"
    ]

    if any(re.search(p, text) for p in attachment_patterns):
        indicators.append(
            "Email co tep dinh kem dang thuc thi co the gay rui ro."
        )

    # Chi tra ve toi da 3 dau hieu
    return indicators[:3]
