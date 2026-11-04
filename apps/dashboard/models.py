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
