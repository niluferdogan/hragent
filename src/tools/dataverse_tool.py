"""Dataverse Tool - Microsoft Dataverse ile izin yönetimi.

Dataverse Web API kullanarak izin kayıtlarını okur/yazar.
Authentication: Managed Identity (DefaultAzureCredential).
"""

import structlog
import httpx
from azure.identity.aio import DefaultAzureCredential

from src.config import get_settings

logger = structlog.get_logger()

# Dataverse tablo adları
LEAVE_TABLE = "cr_leaverequests"  # Custom table - Dataverse'de oluşturulacak
EMPLOYEE_TABLE = "cr_employees"


class DataverseTool:
    """Dataverse üzerinden izin CRUD işlemleri."""

    def __init__(self):
        self.settings = get_settings()
        self._credential: DefaultAzureCredential | None = None
        self._token: str | None = None

    async def _get_headers(self) -> dict:
        """Dataverse API için auth header al."""
        if self._credential is None:
            self._credential = DefaultAzureCredential()

        token = await self._credential.get_token(
            f"{self.settings.dataverse_url}/.default"
        )
        return {
            "Authorization": f"Bearer {token.token}",
            "Content-Type": "application/json",
            "OData-Version": "4.0",
            "Accept": "application/json",
        }

    @property
    def _api_url(self) -> str:
        """Dataverse Web API base URL."""
        return f"{self.settings.dataverse_url}/api/data/v9.2"

    async def get_leave_balance(self, employee_email: str) -> dict:
        """Çalışanın izin bakiyesini getir.

        Args:
            employee_email: Çalışan e-posta adresi.

        Returns:
            İzin bakiye bilgileri.
        """
        logger.info("Getting leave balance", employee=employee_email)

        headers = await self._get_headers()
        filter_query = (
            f"$filter=cr_employee_email eq '{employee_email}' "
            f"and cr_status eq 'approved'"
        )

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}?{filter_query}",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        # Kullanılan günleri hesapla
        used_days = {"yillik": 0, "mazeret": 0, "hastalik": 0}
        for record in data.get("value", []):
            leave_type = record.get("cr_leave_type", "")
            days = record.get("cr_days", 0)
            if leave_type in used_days:
                used_days[leave_type] += days

        # Yıllık haklar (şirket politikasına göre ayarlanır)
        total_days = {"yillik": 14, "mazeret": 5, "hastalik": 10}

        balance = {}
        for lt, total in total_days.items():
            balance[lt] = {
                "toplam": total,
                "kullanilan": used_days.get(lt, 0),
                "kalan": total - used_days.get(lt, 0),
            }

        return {
            "employee": employee_email,
            "bakiye": balance,
        }

    async def create_leave_request(
        self,
        employee_email: str,
        leave_type: str,
        start_date: str,
        end_date: str,
        reason: str = "",
    ) -> dict:
        """Yeni izin talebi oluştur.

        Args:
            employee_email: Çalışan e-posta adresi.
            leave_type: İzin türü (yillik, mazeret, hastalik).
            start_date: Başlangıç tarihi (YYYY-MM-DD).
            end_date: Bitiş tarihi (YYYY-MM-DD).
            reason: İzin nedeni.

        Returns:
            Oluşturulan izin kaydı bilgileri.
        """
        logger.info(
            "Creating leave request",
            employee=employee_email,
            type=leave_type,
            start=start_date,
            end=end_date,
        )

        headers = await self._get_headers()
        payload = {
            "cr_employee_email": employee_email,
            "cr_leave_type": leave_type,
            "cr_start_date": start_date,
            "cr_end_date": end_date,
            "cr_reason": reason,
            "cr_status": "pending",
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._api_url}/{LEAVE_TABLE}",
                headers=headers,
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()

        return {
            "status": "success",
            "message": f"İzin talebi oluşturuldu: {leave_type} ({start_date} → {end_date})",
            "details": payload,
        }

    async def get_leave_history(self, employee_email: str) -> dict:
        """Çalışanın izin geçmişini listele.

        Args:
            employee_email: Çalışan e-posta adresi.

        Returns:
            İzin kayıtları listesi.
        """
        logger.info("Getting leave history", employee=employee_email)

        headers = await self._get_headers()
        filter_query = (
            f"$filter=cr_employee_email eq '{employee_email}'"
            f"&$orderby=cr_start_date desc"
            f"&$top=20"
        )

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._api_url}/{LEAVE_TABLE}?{filter_query}",
                headers=headers,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        records = []
        for r in data.get("value", []):
            records.append(
                {
                    "tarih": f"{r.get('cr_start_date', '')} → {r.get('cr_end_date', '')}",
                    "tur": r.get("cr_leave_type", ""),
                    "gun": r.get("cr_days", 0),
                    "durum": r.get("cr_status", ""),
                    "neden": r.get("cr_reason", ""),
                }
            )

        return {
            "employee": employee_email,
            "toplam_kayit": len(records),
            "izinler": records,
        }

    async def close(self):
        """Async kaynakları temizle."""
        if self._credential:
            await self._credential.close()
