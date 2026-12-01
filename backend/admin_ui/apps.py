r"""
   \==================================================================
   \==   @ Henvo                                                    ==
   \==   @ author: Mai Quoc Viet                                    ==
   \==   @ project: knowledge                                       ==
   \==   @ copyright: (c) 2026 Henvo. All rights reserved.          ==
   \==================================================================
"""

from django.apps import AppConfig


class AdminUiConfig(AppConfig):
    """Admin skin. Must be listed BEFORE django.contrib.admin in INSTALLED_APPS."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "admin_ui"
    verbose_name = "Admin interface"

    def ready(self):
        from django.contrib import admin

        from admin_ui.widgets import install

        # Native date and time pickers in every form (see widgets.py).
        install()
        # No "Show counts" link next to the filters: the quick tabs already
        # carry the numbers that matter, and the link only confused people.
        admin.ModelAdmin.show_facets = admin.ShowFacets.NEVER
