from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("netbox_software_discovery", "0001_initial")]
    operations = [
        migrations.AlterField(model_name="softwareinstallation", name="category", field=models.CharField(choices=[("os", "Os"), ("package", "Package"), ("service", "Service"), ("container", "Container"), ("kubernetes", "Kubernetes"), ("runtime", "Runtime"), ("platform", "Platform"), ("framework", "Framework"), ("other", "Other")], db_index=True, default="package", max_length=32)),
    ]
