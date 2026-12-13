import decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils.text import slugify

from materials.models import Category, Material
from offers.models import Offer
from reservations.models import Reservation
from payments.models import Payment, Transaction
from reviews.models import Review

User = get_user_model()


class Command(BaseCommand):
    help = 'Seeds BuildConnect database with test users, categories, 15 materials, offers, reservations, and transactions.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Starting BuildConnect database seed...'))

        # 1. ADMIN USER
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@buildconnect.com',
                'first_name': 'System',
                'last_name': 'Administrator',
                'role': User.ADMIN,
                'phone': '9876500000',
                'locality': 'Connaught Place, New Delhi',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        admin_user.set_password('admin123')
        admin_user.role = User.ADMIN
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save()
        self.stdout.write(self.style.SUCCESS(f'{"Created" if created else "Updated"} Admin: admin / admin123'))

        # 2. SELLERS
        sellers_info = [
            ('seller1', 'seller123', 'Rajesh', 'Kumar', 'seller1@buildconnect.com', '9876543210', 'Sector 14, Gurugram'),
            ('seller2', 'seller123', 'Anil', 'Sharma', 'seller2@buildconnect.com', '9876543211', 'Whitefield, Bangalore'),
        ]
        sellers = []
        for uname, pwd, fname, lname, email, phone, loc in sellers_info:
            s, s_created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'email': email,
                    'first_name': fname,
                    'last_name': lname,
                    'role': User.SELLER,
                    'phone': phone,
                    'locality': loc,
                }
            )
            s.set_password(pwd)
            s.role = User.SELLER
            s.save()
            sellers.append(s)
            self.stdout.write(self.style.SUCCESS(f'{"Created" if s_created else "Updated"} Seller: {uname} / {pwd}'))

        # 3. CUSTOMERS
        customers_info = [
            ('customer1', 'cust123', 'Vikram', 'Mehta', 'customer1@buildconnect.com', '9876543220', 'Indiranagar, Bangalore'),
            ('customer2', 'cust123', 'Pooja', 'Verma', 'customer2@buildconnect.com', '9876543221', 'Rohini Sector 7, Delhi'),
            ('customer3', 'cust123', 'Rohan', 'Patel', 'customer3@buildconnect.com', '9876543222', 'Andheri West, Mumbai'),
        ]
        customers = []
        for uname, pwd, fname, lname, email, phone, loc in customers_info:
            c, c_created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'email': email,
                    'first_name': fname,
                    'last_name': lname,
                    'role': User.CUSTOMER,
                    'phone': phone,
                    'locality': loc,
                }
            )
            c.set_password(pwd)
            c.role = User.CUSTOMER
            c.save()
            customers.append(c)
            self.stdout.write(self.style.SUCCESS(f'{"Created" if c_created else "Updated"} Customer: {uname} / {pwd}'))

        # 4. 6 CATEGORIES
        category_specs = [
            ('Tiles', 'Floor and wall ceramic, vitrified, and marble leftover tiles', '🧱'),
            ('Bricks', 'Burnt clay, fly-ash, and lightweight AAC blocks', '🧱'),
            ('Timber', 'Teak, pine, sal planks, rafters, and plywood sheets', '🪵'),
            ('Pipes', 'PVC, CPVC, GI, and HDPE plumbing & drainage pipes', '🚰'),
            ('Fittings', 'Brass valves, elbows, conduit boxes, and hardware fittings', '🔩'),
            ('Cement', 'Surplus PPC and OPC 50kg cement bags stored in dry conditions', '🏗️'),
        ]
        categories_dict = {}
        for name, desc, icon in category_specs:
            cat, _ = Category.objects.get_or_create(
                slug=slugify(name),
                defaults={'name': name, 'description': desc, 'icon': icon}
            )
            categories_dict[name] = cat
        self.stdout.write(self.style.SUCCESS('Verified 6 construction material categories.'))

        # 5. 15 SAMPLE MATERIAL LISTINGS
        materials_data = [
            (
                'Kajaria Glazed Ceramic Floor Tiles 600x600mm',
                'Tiles',
                'Leftover 45 boxes of high-gloss ivory floor tiles from a villa construction project. Pristine condition.',
                Material.LIKE_NEW,
                450, Material.SQ_FT, '38.00', sellers[0], 'Sector 14, Gurugram'
            ),
            (
                'Standard Red Clay Wirecut Bricks',
                'Bricks',
                'Surplus high-strength burnt red bricks remaining after boundary wall construction. Excellent for masonry.',
                Material.NEW,
                1500, Material.PCS, '8.50', sellers[0], 'Sohna Road, Gurugram'
            ),
            (
                'Seasoned Burma Teak Wood Planks (6ft x 4in x 1.5in)',
                'Timber',
                'Dry seasoned premium teak wood planks left over from custom door framing. Solid, pest-free.',
                Material.LIKE_NEW,
                60, Material.PCS, '420.00', sellers[0], 'Sector 29, Gurugram'
            ),
            (
                'Finolex Rigid PVC Water Pipe 1.5 inch (10ft length)',
                'Pipes',
                'Unused schedule 40 plumbing pipes with couplers. Stored under shed, undamaged.',
                Material.NEW,
                120, Material.M, '45.00', sellers[0], 'Sector 14, Gurugram'
            ),
            (
                'Jaquar Brass Angle Valves and Bib Taps Set',
                'Fittings',
                'Leftover bathroom fixtures and quarter-turn angle valves from apartment renovation. All in original packaging.',
                Material.NEW,
                18, Material.PCS, '650.00', sellers[0], 'DLF Phase 2, Gurugram'
            ),
            (
                'UltraTech Super PPC Cement 50kg Bags',
                'Cement',
                'Fresh dry bags kept on wooden pallets inside waterproof storage. Manufactured last month.',
                Material.NEW,
                35, Material.BAG, '360.00', sellers[0], 'Manesar Warehouse, Gurugram'
            ),
            (
                'Somany Spanish Finish Wall Tiles 300x450mm',
                'Tiles',
                'Subtle grey-toned ceramic wall tiles suitable for kitchens and washrooms. Remaining excess stock.',
                Material.NEW,
                300, Material.SQ_FT, '32.00', sellers[1], 'Whitefield, Bangalore'
            ),
            (
                'Aerocon Autoclaved Aerated Concrete (AAC) Blocks',
                'Bricks',
                'Eco-friendly thermal insulated lightweight AAC blocks (600x200x150mm). Leftover from floor extension.',
                Material.LIKE_NEW,
                240, Material.PCS, '52.00', sellers[1], 'ITPL Main Road, Bangalore'
            ),
            (
                'Pine Wood Scaffolding Battens (8ft x 2in)',
                'Timber',
                'Clean treated pine wood batten beams used once for ceiling support, completely sound and reusable.',
                Material.USED,
                80, Material.PCS, '180.00', sellers[1], 'Hoodi, Bangalore'
            ),
            (
                'Astral CPVC High Pressure Hot & Cold Pipes 1 inch',
                'Pipes',
                'Heavy-duty hot/cold plumbing pipes leftover from independent house construction.',
                Material.NEW,
                90, Material.M, '75.00', sellers[1], 'Marathahalli, Bangalore'
            ),
            (
                'Anchor Electrical Modular Concealed Metal Boxes',
                'Fittings',
                'GI flush concealed switch boxes 4-module & 8-module size with grounding screws.',
                Material.NEW,
                75, Material.PCS, '40.00', sellers[1], 'Whitefield, Bangalore'
            ),
            (
                'Birla A1 Premium Portland Pozzolana Cement',
                'Cement',
                'Dry sealed 50kg bags stored in moisture-free room. Ready for immediate plastering work.',
                Material.LIKE_NEW,
                25, Material.BAG, '345.00', sellers[1], 'KR Puram, Bangalore'
            ),
            (
                'Italian Botticino Marble Slabs (Assorted Cut Pieces)',
                'Tiles',
                'Polished natural marble offcuts suitable for vanity tops, door thresholds, and window sills.',
                Material.DAMAGED,
                140, Material.SQ_FT, '55.00', sellers[0], 'Sector 14, Gurugram'
            ),
            (
                'Fly Ash Compact Bricks for Partition Walls',
                'Bricks',
                'Machine-compressed fly ash bricks with sharp edges and uniform compressive strength.',
                Material.NEW,
                800, Material.PCS, '6.00', sellers[1], 'Sarjapur Road, Bangalore'
            ),
            (
                'Commercial Marine Plywood Sheets 710 Grade (8x4 ft)',
                'Timber',
                'Waterproof borer-proof ply boards left over from kitchen modular cabinet framing. 18mm thickness.',
                Material.LIKE_NEW,
                12, Material.PCS, '1450.00', sellers[0], 'Sector 14, Gurugram'
            ),
        ]

        materials_list = []
        for name, cat_name, desc, cond, qty, unit, price, seller, loc in materials_data:
            mat, mat_created = Material.objects.get_or_create(
                name=name,
                seller=seller,
                defaults={
                    'category': categories_dict[cat_name],
                    'description': desc,
                    'condition': cond,
                    'quantity': qty,
                    'reserved_qty': 0,
                    'sold_qty': 0,
                    'unit': unit,
                    'price_per_unit': decimal.Decimal(price),
                    'location': loc,
                    'status': Material.ACTIVE,
                }
            )
            materials_list.append(mat)
        self.stdout.write(self.style.SUCCESS('Verified 15 construction material listings.'))

        # 6. SAMPLE OFFERS, RESERVATION, PAYMENT, AND TRANSACTION
        # Offer 1: Accepted & Fully Paid (Order Completed)
        mat1 = materials_list[0]  # Kajaria Tiles
        offer1, o1_created = Offer.objects.get_or_create(
            material=mat1,
            buyer=customers[0],
            seller=mat1.seller,
            defaults={
                'offered_price': decimal.Decimal('34.00'),
                'quantity': 50,
                'message': 'Can you provide 50 sq ft at ₹34/sq ft? I can pick up tomorrow.',
                'status': Offer.ACCEPTED,
            }
        )
        if o1_created or not hasattr(offer1, 'reservation'):
            res1, _ = Reservation.objects.get_or_create(
                offer=offer1,
                defaults={
                    'customer': customers[0],
                    'material': mat1,
                    'quantity': 50,
                    'agreed_price': decimal.Decimal('34.00'),
                    'status': Reservation.COMPLETED,
                }
            )
            # Update material stock: 50 units sold
            mat1.sold_qty = 50
            mat1.reserved_qty = 0
            mat1.save()

            pay1, _ = Payment.objects.get_or_create(
                reservation=res1,
                defaults={
                    'customer': customers[0],
                    'amount': decimal.Decimal('1700.00'),
                    'method': Payment.UPI,
                    'status': Payment.SUCCESS,
                }
            )
            txn1, _ = Transaction.objects.get_or_create(
                payment=pay1,
                defaults={
                    'reservation': res1,
                    'amount': decimal.Decimal('1700.00'),
                    'status': Transaction.COMPLETED,
                }
            )
            # Review on this transaction
            Review.objects.get_or_create(
                transaction=txn1,
                defaults={
                    'reviewer': customers[0],
                    'seller': mat1.seller,
                    'rating': 5,
                    'comment': 'Tiles were exactly as described, zero breakage, and pickup was seamless. Great seller!',
                }
            )

        # Offer 2: Countered Offer (pending customer decision)
        mat2 = materials_list[1]  # Red Bricks
        Offer.objects.get_or_create(
            material=mat2,
            buyer=customers[1],
            seller=mat2.seller,
            defaults={
                'offered_price': decimal.Decimal('7.00'),
                'counter_price': decimal.Decimal('7.80'),
                'quantity': 500,
                'message': 'Need 500 bricks for garden landscape.',
                'seller_message': 'I can offer ₹7.80 per piece for 500 units.',
                'status': Offer.COUNTERED,
            }
        )

        # Offer 3: Pending Offer (waiting for seller response)
        mat3 = materials_list[6]  # Somany Wall Tiles
        Offer.objects.get_or_create(
            material=mat3,
            buyer=customers[2],
            seller=mat3.seller,
            defaults={
                'offered_price': decimal.Decimal('28.00'),
                'quantity': 100,
                'message': 'Looking for 100 sq ft for bathroom repair. Let me know if agreeable.',
                'status': Offer.PENDING,
            }
        )

        # 7. GENERATE MATERIAL MOCKUP IMAGES
        from django.core.management import call_command
        try:
            call_command('generate_images')
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Could not generate images automatically: {e}'))

        self.stdout.write(self.style.SUCCESS('\n========================================='))
        self.stdout.write(self.style.SUCCESS('🎉 BUILDCONNECT SEEDING COMPLETE!'))
        self.stdout.write(self.style.SUCCESS('========================================='))
        self.stdout.write('Credentials to test in Viva/Evaluation:')
        self.stdout.write('  Role: ADMIN     | Username: admin     | Password: admin123')
        self.stdout.write('  Role: SELLER    | Username: seller1   | Password: seller123')
        self.stdout.write('  Role: SELLER    | Username: seller2   | Password: seller123')
        self.stdout.write('  Role: CUSTOMER  | Username: customer1 | Password: cust123')
        self.stdout.write('  Role: CUSTOMER  | Username: customer2 | Password: cust123')
        self.stdout.write('  Role: CUSTOMER  | Username: customer3 | Password: cust123')
        self.stdout.write(self.style.SUCCESS('=========================================\n'))
