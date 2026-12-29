from django.db import models


class EtusOrganization(models.Model):
    """Which pretix organization an ElectrifyingTheUS organization got. One each, so a repeated request is safe."""
    etus_id = models.CharField(max_length=100, unique=True)
    organizer = models.OneToOneField("pretixbase.Organizer", on_delete=models.CASCADE, related_name="etus")
    invited = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)


class EtusEvent(models.Model):
    """Which pretix event an ElectrifyingTheUS event got. Deleting the pretix event deletes this, so it can be asked for again."""
    etus_id = models.CharField(max_length=100, unique=True)
    event = models.OneToOneField("pretixbase.Event", on_delete=models.CASCADE, related_name="etus")
    created_at = models.DateTimeField(auto_now_add=True)
