"""Leave Storage — in-memory leave management backend.

Replaces Dataverse for local development and testing.
Can be swapped with DataverseTool for production Dataverse integration.
"""

import uuid
from datetime import datetime, date

import structlog

logger = structlog.get_logger()


# Annual entitlements per leave type (days)
DEFAULT_ENTITLEMENTS = {
    "annual": 14,
    "personal": 5,
    "sick": 10,
}

# In-memory store: employee_email -> list of leave records
_leave_store: dict[str, list[dict]] = {}


def _calculate_days(start_date: str, end_date: str) -> int:
    """Calculate business days between two dates."""
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    if end < start:
        return 0
    total = 0
    current = start
    while current <= end:
        if current.weekday() < 5:  # Mon-Fri
            total += 1
        current = date.fromordinal(current.toordinal() + 1)
    return total


class LeaveStorageTool:
    """In-memory leave management for development/testing.

    Drop-in replacement for DataverseTool — same method signatures.
    """

    def __init__(self):
        self._seed_demo_data()

    def _seed_demo_data(self):
        """Add sample data for demo/testing."""
        if _leave_store:
            return  # Already seeded

        demo_email = "demo@nexusdynamics.com"
        _leave_store[demo_email] = [
            {
                "id": str(uuid.uuid4()),
                "employee_email": demo_email,
                "leave_type": "annual",
                "start_date": "2025-01-06",
                "end_date": "2025-01-10",
                "days": 5,
                "reason": "Family vacation",
                "status": "approved",
                "created_at": "2024-12-20T10:00:00",
            },
            {
                "id": str(uuid.uuid4()),
                "employee_email": demo_email,
                "leave_type": "sick",
                "start_date": "2025-03-17",
                "end_date": "2025-03-18",
                "days": 2,
                "reason": "Flu",
                "status": "approved",
                "created_at": "2025-03-17T08:30:00",
            },
            {
                "id": str(uuid.uuid4()),
                "employee_email": demo_email,
                "leave_type": "personal",
                "start_date": "2025-04-25",
                "end_date": "2025-04-25",
                "days": 1,
                "reason": "Personal appointment",
                "status": "approved",
                "created_at": "2025-04-20T14:00:00",
            },
        ]
        logger.info("Demo leave data seeded", employee=demo_email, records=3)

    async def get_leave_balance(self, employee_email: str) -> dict:
        """Get an employee's leave balance.

        Args:
            employee_email: Employee email address.

        Returns:
            Leave balance information.
        """
        logger.info("Getting leave balance", employee=employee_email)

        records = _leave_store.get(employee_email, [])

        # Calculate used days from approved records
        used_days: dict[str, int] = {"annual": 0, "personal": 0, "sick": 0}
        for record in records:
            if record.get("status") == "approved":
                lt = record.get("leave_type", "")
                if lt in used_days:
                    used_days[lt] += record.get("days", 0)

        # Build balance
        balance = {}
        for lt, total in DEFAULT_ENTITLEMENTS.items():
            balance[lt] = {
                "total": total,
                "used": used_days.get(lt, 0),
                "remaining": total - used_days.get(lt, 0),
            }

        return {
            "employee": employee_email,
            "balance": balance,
        }

    async def create_leave_request(
        self,
        employee_email: str,
        leave_type: str,
        start_date: str,
        end_date: str,
        reason: str = "",
    ) -> dict:
        """Create a new leave request.

        Args:
            employee_email: Employee email address.
            leave_type: Leave type (annual, personal, sick).
            start_date: Start date (YYYY-MM-DD).
            end_date: End date (YYYY-MM-DD).
            reason: Reason for leave.

        Returns:
            Created leave record details.
        """
        logger.info(
            "Creating leave request",
            employee=employee_email,
            type=leave_type,
            start=start_date,
            end=end_date,
        )

        # Validate leave type
        if leave_type not in DEFAULT_ENTITLEMENTS:
            return {
                "status": "error",
                "message": f"Invalid leave type: {leave_type}. Must be one of: annual, personal, sick",
            }

        # Calculate business days
        days = _calculate_days(start_date, end_date)
        if days <= 0:
            return {
                "status": "error",
                "message": "End date must be after start date.",
            }

        # Check remaining balance
        balance_info = await self.get_leave_balance(employee_email)
        remaining = balance_info["balance"][leave_type]["remaining"]
        if days > remaining:
            return {
                "status": "error",
                "message": (
                    f"Insufficient {leave_type} leave balance. "
                    f"Requested: {days} days, Remaining: {remaining} days."
                ),
            }

        # Create the record
        record = {
            "id": str(uuid.uuid4()),
            "employee_email": employee_email,
            "leave_type": leave_type,
            "start_date": start_date,
            "end_date": end_date,
            "days": days,
            "reason": reason,
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
        }

        if employee_email not in _leave_store:
            _leave_store[employee_email] = []
        _leave_store[employee_email].append(record)

        logger.info("Leave request created", record_id=record["id"], days=days)

        return {
            "status": "success",
            "message": f"Leave request created: {leave_type} ({start_date} → {end_date}, {days} business days)",
            "details": {
                "id": record["id"],
                "employee_email": employee_email,
                "leave_type": leave_type,
                "start_date": start_date,
                "end_date": end_date,
                "days": days,
                "reason": reason,
                "status": "pending",
            },
        }

    async def get_leave_history(self, employee_email: str) -> dict:
        """List an employee's leave history.

        Args:
            employee_email: Employee email address.

        Returns:
            List of leave records.
        """
        logger.info("Getting leave history", employee=employee_email)

        records = _leave_store.get(employee_email, [])

        # Sort by start_date descending
        sorted_records = sorted(
            records, key=lambda r: r.get("start_date", ""), reverse=True
        )

        leaves = []
        for r in sorted_records[:20]:
            leaves.append(
                {
                    "id": r.get("id", ""),
                    "dates": f"{r.get('start_date', '')} → {r.get('end_date', '')}",
                    "type": r.get("leave_type", ""),
                    "days": r.get("days", 0),
                    "status": r.get("status", ""),
                    "reason": r.get("reason", ""),
                }
            )

        return {
            "employee": employee_email,
            "total_records": len(leaves),
            "leaves": leaves,
        }

    async def close(self):
        """Clean up resources (no-op for in-memory)."""
        pass
