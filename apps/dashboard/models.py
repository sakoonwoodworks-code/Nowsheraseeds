from django.db import models

class WebsiteInquiry(models.Model):
    STATUS_CHOICES = [
        ('New', 'New / Unread'),
        ('Contacted', 'Contacted / Followed Up'),
        ('Converted', 'Converted to Sale / Order'),
        ('Closed', 'Closed / Inactive'),
    ]

    inquiry_no = models.CharField(max_length=50, unique=True, editable=False)
    name = models.CharField(max_length=200, verbose_name="Farmer / Buyer Name")
    phone = models.CharField(max_length=50, verbose_name="Mobile / WhatsApp No")
    crop_interest = models.CharField(max_length=200, verbose_name="Seed Variety of Interest")
    quantity = models.CharField(max_length=150, blank=True, null=True, verbose_name="Estimated Quantity (Bags / Acre)")
    message = models.TextField(blank=True, null=True, verbose_name="Message / Delivery City / Farm Location")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='New')
    internal_notes = models.TextField(blank=True, null=True, verbose_name="Internal Follow-up Notes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Website Seed Inquiry"
        verbose_name_plural = "Website Seed Inquiries"

    def save(self, *args, **kwargs):
        if not self.inquiry_no:
            last = WebsiteInquiry.objects.order_by('-id').first()
            last_id = last.id if last else 0
            self.inquiry_no = f"INQ-{(last_id + 1):04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.inquiry_no} - {self.name} ({self.crop_interest})"

    def get_whatsapp_url(self):
        """Clean phone digits and return direct wa.me link"""
        clean_num = ''.join(c for c in self.phone if c.isdigit())
        if clean_num.startswith('03'):
            clean_num = '92' + clean_num[1:]
        elif not clean_num.startswith('92') and len(clean_num) == 10:
            clean_num = '92' + clean_num
        return f"https://wa.me/{clean_num}?text=Assalam-o-Alaikum%20{self.name},%20regarding%20your%20seed%20inquiry%20at%20Nowshera%20Seeds%20Corporation"


class WebsiteFeedback(models.Model):
    """Customer feedback / reviews submitted from the public website."""

    RATING_CHOICES = [
        (5, '5 - Excellent'),
        (4, '4 - Good'),
        (3, '3 - Average'),
        (2, '2 - Poor'),
        (1, '1 - Very poor'),
    ]

    STATUS_CHOICES = [
        ('New', 'New / Awaiting Review'),
        ('Published', 'Published on Website'),
        ('Hidden', 'Hidden / Not Published'),
    ]

    feedback_no = models.CharField(max_length=50, unique=True, editable=False)
    name = models.CharField(max_length=200, verbose_name="Customer Name")
    phone = models.CharField(max_length=50, blank=True, null=True, verbose_name="Mobile / WhatsApp No")
    district = models.CharField(max_length=120, blank=True, null=True, verbose_name="District / City")
    crop_interest = models.CharField(max_length=200, blank=True, null=True, verbose_name="Crop / Variety")
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES, default=5, verbose_name="Star Rating")
    message = models.TextField(verbose_name="Feedback / Review")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='New')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Website Customer Feedback"
        verbose_name_plural = "Website Customer Feedback"

    def save(self, *args, **kwargs):
        if not self.feedback_no:
            last = WebsiteFeedback.objects.order_by('-id').first()
            last_id = last.id if last else 0
            self.feedback_no = f"FB-{(last_id + 1):04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.feedback_no} - {self.name} ({self.rating}/5)"

    @property
    def initials(self):
        parts = [p for p in (self.name or '').split() if p]
        return ''.join(p[0].upper() for p in parts[:2]) or 'F'

    @property
    def filled_stars(self):
        return range(max(0, min(5, self.rating or 0)))

    @property
    def empty_stars(self):
        return range(max(0, 5 - (self.rating or 0)))
