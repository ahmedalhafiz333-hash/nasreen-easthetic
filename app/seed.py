from datetime import date, datetime, timedelta

from app import db
SEED_ARTICLES = [
    {
        "slug": "gentle-skin-routine",
        "title": "روتين بسيط لبشرة صحية ومتوازنة",
        "category": "العناية بالبشرة",
        "excerpt": "خطوات يومية لطيفة تساعد على دعم حاجز البشرة دون تعقيد أو مبالغة.",
        "body": "ابدئي بغسول لطيف يناسب نوع بشرتك، ثم استخدمي مرطباً مناسباً وواقي شمس واسع الطيف صباحاً. في المساء، أزيلي المكياج ونظفي البشرة بلطف. أدخلي أي منتج جديد بالتدريج، وأوقفيه إذا ظهر تهيج مستمر. تختلف الاحتياجات من شخص لآخر؛ استشارة طبيب الجلدية تساعدك على اختيار روتين آمن.",
        "cover": "https://images.unsplash.com/photo-1556229010-6c3f2c9ca5f8?auto=format&fit=crop&w=960&q=85",
        "featured": True,
    },
    {
        "slug": "sun-protection-everyday",
        "title": "واقي الشمس: عادة يومية لكل الفصول",
        "category": "الوقاية من الشمس",
        "excerpt": "تعرفي على طريقة اختيار واقي الشمس واستخدامه في روتينك اليومي.",
        "body": "اختاري واقياً واسع الطيف بعامل حماية مناسب، وضعي كمية كافية على المناطق المكشوفة قبل التعرض للشمس. أعيدي التطبيق عند البقاء خارج المنزل لفترات طويلة أو بعد السباحة والتعرق. القبعة والظل والملابس الواقية تكمل الحماية، ولا يغني الواقي عن تجنب أشعة الظهيرة قدر الإمكان.",
        "cover": "https://images.unsplash.com/photo-1501004318641-b39e6451bec6?auto=format&fit=crop&w=960&q=85",
        "featured": True,
    },
    {
        "slug": "acne-care",
        "title": "التعامل مع حب الشباب بهدوء",
        "category": "العناية بالبشرة",
        "excerpt": "لماذا تحتاج علاجات حب الشباب إلى خطة منتظمة ومتابعة؟",
        "body": "حب الشباب حالة شائعة ولها خيارات علاج متعددة. تجنبي عصر الحبوب أو استخدام وصفات منزلية مهيجة، واستخدمي منتجات غير مسببة لانسداد المسام. قد يحتاج العلاج إلى أسابيع حتى تظهر نتيجته، كما تختلف الخطة حسب نوع الحالة. راجعي طبيب الجلدية إذا كانت الحبوب مؤلمة أو تترك ندبات.",
        "cover": "https://images.unsplash.com/photo-1616394584738-fc6e612e71b9?auto=format&fit=crop&w=960&q=85",
        "featured": False,
    },
    {
        "slug": "hair-scalp-basics",
        "title": "متى يحتاج تساقط الشعر إلى تقييم طبي؟",
        "category": "الشعر",
        "excerpt": "أسباب تساقط الشعر متعددة، والتشخيص المبكر يساعد في اختيار الخطوة المناسبة.",
        "body": "قد يرتبط تساقط الشعر بعوامل وراثية أو تغيرات صحية أو نقص بعض العناصر أو التوتر. سجلي وقت بدء المشكلة وأي تغييرات صحية أو دوائية، وتجنبي العلاجات العشوائية. التقييم الطبي قد يتضمن فحص فروة الرأس وطلب تحاليل بحسب الحالة. لا توجد خطة واحدة تناسب الجميع.",
        "cover": "https://images.unsplash.com/photo-1522337360788-8b13dee7a37e?auto=format&fit=crop&w=960&q=85",
        "featured": False,
    },
]

SEED_TESTIMONIALS = [
    {
        "slug": "sarah-glow-and-dark-circles",
        "display_name": "سارة",
        "service_tag": "إبر النضارة وعلاج الهالات",
        "rating": 5,
        "message": "تجربتي مع الدكتورة نسرين محمد عثمان في إبر النضارة والهالات كانت ممتازة بكل المقاييس. لمست فرقاً واضحاً في نضارة بشرتي وإشراقتها، ومنطقة الهالات أصبحت أجمل وأكثر حيوية بمظهر طبيعي جداً. أكثر ما أعجبني دقتها، واهتمامها بالتفاصيل، وحرصها على أن تكون النتيجة متوازنة وناعمة. شكراً دكتورة نسرين على احترافيتك وذوقك، وبكل تأكيد ليست آخر زيارة.",
    },
    {
        "slug": "clinic-care-testimonial-1",
        "display_name": "عميلة بالعيادة",
        "service_tag": "العناية التجميلية والجلدية",
        "rating": 5,
        "message": "عيادة راقية ومرتبة جداً، والدكتورة نسرين أكثر من رائعة، شغلها ولا غلطة. أتشرف بالأنامل المبدعة والشغل المتقن من يدين الدكتورة نسرين محمد عثمان استشارية الجلدية والتجميل، وطاقم الاستقبال قمة في الذوق والتعاون. شكراً إلى ما لا حد.",
    },
    {
        "slug": "clinic-care-testimonial-2",
        "display_name": "عميلة بالعيادة",
        "service_tag": "جلسة فيلر 1 مل",
        "rating": 5,
        "message": "شغل الدكتورة نسرين محمد عثمان رهيب ما شاء الله، سويت عندها فيلر 1 مل ويدها خفيفة وشغلها خيال، سوت لي مثل ما أبي وأحلى. تسلم يدها.",
    },
]


def seed_database(app):
    from app.models import Article, AvailabilitySlot, Booking, ClinicSettings, ClinicTestimonial, Media

    settings = ClinicSettings.query.first()
    if not settings:
        settings = ClinicSettings(
            bio="رعاية جلدية وتجميلية تجمع بين المعرفة الطبية، الاستماع لاحتياجاتك، وخطة علاج مصممة بعناية.",
            credentials="استشارية الأمراض الجلدية والتجميل",
            working_hours="الأحد – الخميس · ١٠ صباحاً – ٦ مساءً",
            location="مجمع الوسام الطبي، الطائف، المملكة العربية السعودية",
            whatsapp="966538252576",
        )
        db.session.add(settings)
        db.session.flush()
    if not settings.contact_defaults_applied:
        settings.location = "مجمع الوسام الطبي، الطائف، المملكة العربية السعودية"
        settings.whatsapp = "966538252576"
        settings.contact_defaults_applied = True

    if not settings.demo_articles_seeded:
        if not Article.query.first():
            for item in SEED_ARTICLES:
                db.session.add(Article(**item, published=True))
        settings.demo_articles_seeded = True
    for item in SEED_TESTIMONIALS:
        testimonial = ClinicTestimonial.query.filter_by(slug=item["slug"]).first()
        if testimonial is None:
            testimonial = ClinicTestimonial(**item)
            db.session.add(testimonial)
        else:
            for field, value in item.items():
                setattr(testimonial, field, value)
        testimonial.published = True
    if not settings.demo_media_seeded:
        if not Media.query.first():
            db.session.add_all([
                Media(
                    title="فيديو تجريبي للمعرض",
                    description="عنصر اختبار لعرض مشغل الفيديو. استبدليه بمحتوى طبي مُراجع قبل النشر.",
                    category="نصائح طبية",
                    media_type="video",
                    source="https://www.youtube-nocookie.com/embed/ScMzIvxBSi4",
                ),
                Media(
                    title="مساحة هادئة للعناية بك",
                    description="أجواء العيادة وتجربة رعاية مريحة وخاصة.",
                    category="من العيادة",
                    media_type="image",
                    source="https://images.unsplash.com/photo-1570172619644-dfd03ed5d881?auto=format&fit=crop&w=1200&q=85",
                ),
                Media(
                    title="روتين ترطيب البشرة",
                    description="اختيار المنتجات المناسبة يبدأ بفهم نوع البشرة.",
                    category="العناية بالبشرة",
                    media_type="image",
                    source="https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=1200&q=85",
                ),
            ])
        settings.demo_media_seeded = True
    if not settings.demo_bookings_seeded:
        if not Booking.query.first():
            today = date.today()
            db.session.add_all([
                Booking(
                    reference="NA-1042",
                    patient_name="سارة تجريبية العتيبي",
                    phone="+00000000001",
                    age=29,
                    gender="أنثى",
                    visit_type="حضورية في العيادة",
                    service="استشارة جلدية",
                    preferred_date=today.isoformat(),
                    preferred_time="صباحاً · ١٠ ص – ١ م",
                    case_description="سجل تجريبي للعرض الأولي للوحة المواعيد. لا يحتوي على بيانات مريضة حقيقية.",
                    status="جديدة",
                ),
                Booking(
                    reference="NA-1043",
                    patient_name="ليان تجريبية الحربي",
                    phone="+00000000002",
                    age=34,
                    gender="أنثى",
                    visit_type="استشارة عن بُعد",
                    service="علاج التصبغات والكلف",
                    preferred_date=today.isoformat(),
                    preferred_time="بعد الظهر · ١ م – ٤ م",
                    case_description="سجل تجريبي للعرض الأولي للوحة المواعيد. لا يحتوي على بيانات مريضة حقيقية.",
                    status="مؤكدة",
                ),
                Booking(
                    reference="NA-1044",
                    patient_name="ريم تجريبية القحطاني",
                    phone="+00000000003",
                    age=26,
                    gender="أنثى",
                    visit_type="حضورية في العيادة",
                    service="علاج حب الشباب وآثاره",
                    preferred_date=(today + timedelta(days=2)).isoformat(),
                    preferred_time="مساءً · ٤ م – ٦ م",
                    case_description="سجل تجريبي للعرض الأولي للوحة المواعيد. لا يحتوي على بيانات مريضة حقيقية.",
                    status="جديدة",
                ),
            ])
        settings.demo_bookings_seeded = True
    if not settings.availability_seeded:
        if not AvailabilitySlot.query.first():
            current_date = date.today()
            seeded_days = 0
            offset = 1
            while seeded_days < 10:
                slot_date = current_date + timedelta(days=offset)
                offset += 1
                if slot_date.weekday() in {4, 5}:
                    continue
                for start_time, end_time in [("10:00", "11:00"), ("13:00", "14:00"), ("16:00", "17:00")]:
                    db.session.add(AvailabilitySlot(
                        slot_date=slot_date,
                        start_time=start_time,
                        end_time=end_time,
                    ))
                seeded_days += 1
        settings.availability_seeded = True
    db.session.commit()
