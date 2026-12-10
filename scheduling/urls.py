from django.urls import path

from . import staff, views

urlpatterns = [
    path("staff/", staff.staff_schedule, name="staff-schedule"),
    path("staff/new/", staff.staff_create_timetable, name="staff-timetable-create"),
    path("staff/slots/new/", staff.staff_slot, name="staff-slot-create"),
    path("staff/<int:pk>/", staff.staff_schedule, name="staff-timetable"),
    path("staff/<int:pk>/lessons/new/", staff.staff_entry, name="staff-entry-create"),
    path("staff/<int:pk>/lessons/<int:entry_pk>/edit/", staff.staff_entry, name="staff-entry-edit"),
    path("staff/<int:pk>/lessons/<int:entry_pk>/delete/", staff.staff_delete_entry, name="staff-entry-delete"),
    path("", views.schedule, name="schedule"),
    path("export/", views.export_csv, name="schedule-export"),
    path("new/", views.timetable_edit, name="timetable-create"),
    path("<int:pk>/", views.schedule, name="timetable-detail"),
    path("<int:pk>/export/", views.export_csv, name="timetable-export"),
    path("<int:pk>/edit/", views.timetable_edit, name="timetable-edit"),
    path("<int:pk>/delete/", views.schedule_delete, name="timetable-delete"),
    path("<int:pk>/publish/", views.set_publication, {"published": True}, name="timetable-publish"),
    path("<int:pk>/unpublish/", views.set_publication, {"published": False}, name="timetable-unpublish"),
    path("<int:pk>/entries/new/", views.entry_edit, name="entry-create"),
    path("<int:pk>/entries/<int:entry_pk>/edit/", views.entry_edit, name="entry-edit"),
    path("<int:pk>/entries/<int:entry_pk>/delete/", views.schedule_delete, name="entry-delete"),
]
