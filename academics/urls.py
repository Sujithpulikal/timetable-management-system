from django.urls import path

from . import views

urlpatterns = [
    path("", views.catalog_index, name="catalog"),
    path("<slug:key>/", views.catalog_list, name="catalog-list"),
    path("<slug:key>/new/", views.catalog_edit, name="catalog-create"),
    path("<slug:key>/<int:pk>/edit/", views.catalog_edit, name="catalog-edit"),
    path("<slug:key>/<int:pk>/delete/", views.catalog_delete, name="catalog-delete"),
]
