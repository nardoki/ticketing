from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import OrganizerProfile
from apps.events.models import Event, StaffAssignment, TicketType
from apps.finance.models import PayoutAccount, PayoutRequest, PlatformSettings
from apps.finance.services import approve_payout_request, create_payout_request
from apps.sales.services import (
    create_online_booking,
    create_online_payment,
    create_pos_sale,
    simulate_online_payment,
)

User = get_user_model()


class Command(BaseCommand):
    help = "Seed demo data for all roles, events, sales, and payouts."

    def handle(self, *args, **options):
        if User.objects.filter(email="admin@ticketing.test").exists():
            self.stdout.write(self.style.WARNING("Demo data already seeded. Skipping."))
            self._print_credentials()
            return

        now = timezone.now()
        PlatformSettings.get_solo()

        admin = User.objects.create_superuser(
            email="admin@ticketing.test",
            password="AdminPass123!",
            full_name="System Admin",
        )

        org1 = User.objects.create_user(
            email="org1@ticketing.test",
            password="OrgPass123!",
            full_name="Abebe Kebede",
            phone="+251911000001",
            role=User.Role.ORGANIZER,
        )
        OrganizerProfile.objects.create(
            user=org1,
            organization_name="Addis Live Events",
            description="Concerts and cultural festivals in Addis Ababa.",
            phone="+251911000001",
            status=OrganizerProfile.Status.APPROVED,
            reviewed_by=admin,
            reviewed_at=now,
        )

        org2 = User.objects.create_user(
            email="org2@ticketing.test",
            password="OrgPass123!",
            full_name="Sara Tesfaye",
            phone="+251911000002",
            role=User.Role.ORGANIZER,
        )
        OrganizerProfile.objects.create(
            user=org2,
            organization_name="Tech Summit Ethiopia",
            description="Developer conferences and workshops.",
            phone="+251911000002",
            status=OrganizerProfile.Status.APPROVED,
            reviewed_by=admin,
            reviewed_at=now,
        )

        org_pending = User.objects.create_user(
            email="pending@ticketing.test",
            password="OrgPass123!",
            full_name="Dawit Mekonnen",
            phone="+251911000003",
            role=User.Role.ORGANIZER,
        )
        OrganizerProfile.objects.create(
            user=org_pending,
            organization_name="Pending Events Co",
            description="Awaiting admin approval.",
            phone="+251911000003",
            status=OrganizerProfile.Status.PENDING,
        )

        att1 = User.objects.create_user(
            email="attendee1@ticketing.test",
            password="AttendeePass123!",
            full_name="Hanna Girma",
            phone="+251911000010",
            role=User.Role.ATTENDEE,
        )
        att2 = User.objects.create_user(
            email="attendee2@ticketing.test",
            password="AttendeePass123!",
            full_name="Yonas Tadesse",
            phone="+251911000011",
            role=User.Role.ATTENDEE,
        )

        pos1 = User.objects.create_user(
            email="pos1@ticketing.test",
            password="StaffPass123!",
            full_name="POS Cashier 1",
            role=User.Role.POS,
            created_by=org1,
        )
        scanner1 = User.objects.create_user(
            email="scanner1@ticketing.test",
            password="StaffPass123!",
            full_name="Gate Scanner 1",
            role=User.Role.SCANNER,
            created_by=org1,
        )
        pos2 = User.objects.create_user(
            email="pos2@ticketing.test",
            password="StaffPass123!",
            full_name="POS Cashier 2",
            role=User.Role.POS,
            created_by=org2,
        )
        scanner2 = User.objects.create_user(
            email="scanner2@ticketing.test",
            password="StaffPass123!",
            full_name="Gate Scanner 2",
            role=User.Role.SCANNER,
            created_by=org2,
        )

        # Events
        ev1 = Event.objects.create(
            organizer=org1,
            title="Addis Jazz Night 2026",
            description="An unforgettable evening of Ethio-jazz and soul.",
            category="Music",
            venue="Millennium Hall, Addis Ababa",
            start_time=now + timedelta(days=14),
            end_time=now + timedelta(days=14, hours=5),
            status=Event.Status.PUBLISHED,
        )
        ev2 = Event.objects.create(
            organizer=org1,
            title="Summer Food & Art Expo",
            description="Local culinary showcase and contemporary art.",
            category="Festival",
            venue="Friendship Park, Addis Ababa",
            start_time=now + timedelta(days=30),
            end_time=now + timedelta(days=30, hours=8),
            status=Event.Status.PUBLISHED,
        )
        ev3 = Event.objects.create(
            organizer=org2,
            title="East Africa DevConf 2026",
            description="Two-day engineering and AI conference.",
            category="Tech",
            venue="Skylight Hotel, Addis Ababa",
            start_time=now + timedelta(days=21),
            end_time=now + timedelta(days=22),
            status=Event.Status.PUBLISHED,
        )
        Event.objects.create(
            organizer=org2,
            title="Draft AI Workshop",
            description="Hands-on LLM workshop (draft).",
            category="Tech",
            venue="Tech Hub",
            start_time=now + timedelta(days=45),
            end_time=now + timedelta(days=45, hours=4),
            status=Event.Status.DRAFT,
        )

        sale_start = now - timedelta(days=1)
        sale_end = now + timedelta(days=13)

        tt1_ga = TicketType.objects.create(
            event=ev1, name="General Admission", price=Decimal("500.00"),
            total_quantity=200, max_per_purchase=5, sale_start=sale_start, sale_end=sale_end,
        )
        tt1_vip = TicketType.objects.create(
            event=ev1, name="VIP Lounge", price=Decimal("1500.00"),
            total_quantity=50, max_per_purchase=4, sale_start=sale_start, sale_end=sale_end,
        )
        tt2_day = TicketType.objects.create(
            event=ev2, name="Day Pass", price=Decimal("300.00"),
            total_quantity=300, max_per_purchase=6, sale_start=sale_start, sale_end=now + timedelta(days=29),
        )
        tt3_std = TicketType.objects.create(
            event=ev3, name="Standard Pass", price=Decimal("1200.00"),
            total_quantity=150, max_per_purchase=5, sale_start=sale_start, sale_end=now + timedelta(days=20),
        )
        tt3_pro = TicketType.objects.create(
            event=ev3, name="Pro Workshop Pass", price=Decimal("2500.00"),
            total_quantity=40, max_per_purchase=2, sale_start=sale_start, sale_end=now + timedelta(days=20),
        )

        # Assign staff
        StaffAssignment.objects.create(event=ev1, staff=pos1, assigned_by=org1)
        StaffAssignment.objects.create(event=ev1, staff=scanner1, assigned_by=org1)
        StaffAssignment.objects.create(event=ev2, staff=pos1, assigned_by=org1)
        StaffAssignment.objects.create(event=ev3, staff=pos2, assigned_by=org2)
        StaffAssignment.objects.create(event=ev3, staff=scanner2, assigned_by=org2)

        # Confirmed online bookings via real services
        b1 = create_online_booking(
            user=att1,
            event=ev1,
            items=[{"ticket_type": tt1_ga.id, "quantity": 2}, {"ticket_type": tt1_vip.id, "quantity": 1}],
        )
        p1 = create_online_payment(booking_id=b1.id, user=att1)
        simulate_online_payment(payment_id=p1.id, user=att1, result="success")

        b2 = create_online_booking(
            user=att2,
            event=ev3,
            items=[{"ticket_type": tt3_std.id, "quantity": 2}],
        )
        p2 = create_online_payment(booking_id=b2.id, user=att2)
        simulate_online_payment(payment_id=p2.id, user=att2, result="success")

        # POS cash sales via real services
        create_pos_sale(
            staff_user=pos1,
            event=ev1,
            items=[{"ticket_type": tt1_ga.id, "quantity": 3}],
        )
        create_pos_sale(
            staff_user=pos2,
            event=ev3,
            items=[{"ticket_type": tt3_pro.id, "quantity": 1}],
        )

        # Payout accounts and payout requests (1 approved, 1 pending)
        acc1 = PayoutAccount.objects.create(
            organizer=org1,
            account_type=PayoutAccount.AccountType.BANK,
            bank_or_provider="Commercial Bank of Ethiopia",
            account_name="Addis Live Events PLC",
            account_number="1000123456789",
            is_default=True,
        )
        PayoutAccount.objects.create(
            organizer=org2,
            account_type=PayoutAccount.AccountType.BANK,
            bank_or_provider="Awash Bank",
            account_name="Tech Summit Ethiopia",
            account_number="0130098765432",
            is_default=True,
        )

        pr_approved = create_payout_request(
            organizer=org1,
            payout_account=acc1,
            amount=Decimal("1000.00"),
        )
        approve_payout_request(
            payout_id=pr_approved.id,
            admin_user=admin,
            admin_notes="Initial demo settlement",
        )
        create_payout_request(
            organizer=org1,
            payout_account=acc1,
            amount=Decimal("500.00"),
        )

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
        self._print_credentials()

    def _print_credentials(self):
        self.stdout.write("\nDemo Credentials:")
        self.stdout.write("  Admin:             admin@ticketing.test / AdminPass123!")
        self.stdout.write("  Organizer 1 (ok):  org1@ticketing.test / OrgPass123!")
        self.stdout.write("  Organizer 2 (ok):  org2@ticketing.test / OrgPass123!")
        self.stdout.write("  Organizer (pend):  pending@ticketing.test / OrgPass123!")
        self.stdout.write("  Attendee 1:        attendee1@ticketing.test / AttendeePass123!")
        self.stdout.write("  Attendee 2:        attendee2@ticketing.test / AttendeePass123!")
        self.stdout.write("  POS 1:             pos1@ticketing.test / StaffPass123!")
        self.stdout.write("  Scanner 1:         scanner1@ticketing.test / StaffPass123!")
        self.stdout.write("  POS 2:             pos2@ticketing.test / StaffPass123!")
        self.stdout.write("  Scanner 2:         scanner2@ticketing.test / StaffPass123!\n")
