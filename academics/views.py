from copy import copy

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from accounts.access import admin_required
from accounts.models import User
from scheduling.services import (
    check_catalog_change, check_catalog_delete, schedule_write, validate_catalog_dependents,
)

from .catalog import CATALOG
from .forms import catalog_form


def get_resource(key):
    if key not in CATALOG:
        raise Http404
    return CATALOG[key]


@admin_required
def catalog_index(request):
    return render(request, "catalog/index.html", {"catalog": CATALOG})


@admin_required
def catalog_list(request, key):
    resource = get_resource(key)
    page = Paginator(resource.model.objects.order_by("pk"), 30).get_page(request.GET.get("page"))
    return render(request, "catalog/list.html", {"resource": resource, "key": key, "page_obj": page})


@admin_required
@require_http_methods(["GET", "POST"])
def catalog_edit(request, key, pk=None):
    resource = get_resource(key)
    if request.method == "POST":
        with schedule_write():
            record = get_object_or_404(resource.model, pk=pk) if pk else None
            previous = copy(record) if record else None
            form = catalog_form(resource, record, request.POST)
            if form.is_valid():
                try:
                    with transaction.atomic():
                        updated = form.save(commit=False)
                        if isinstance(updated, User) and updated.pk == request.user.pk and not (
                            updated.is_active and updated.role == User.Role.ADMIN
                        ):
                            raise ValidationError("Keep your own administrator account active.")
                        check_catalog_change(previous, updated)
                        updated.save()
                        validate_catalog_dependents(updated)
                except ValidationError as error:
                    for message in error.messages:
                        form.add_error(None, message)
                else:
                    messages.success(request, "Record saved.")
                    return redirect("catalog-list", key=key)
    else:
        record = get_object_or_404(resource.model, pk=pk) if pk else None
        form = catalog_form(resource, record)
    return render(request, "common/form.html", {
        "title": resource.title, "editing": bool(pk), "form": form,
        "back_route": "catalog-list", "back_arg": key,
    })


@admin_required
@require_http_methods(["GET", "POST"])
def catalog_delete(request, key, pk):
    resource = get_resource(key)
    if request.method == "POST":
        with schedule_write():
            record = get_object_or_404(resource.model, pk=pk)
            try:
                if isinstance(record, User) and record.pk == request.user.pk:
                    raise ValidationError("You cannot delete your own account.")
                check_catalog_delete(record)
                record.delete()
            except ValidationError as error:
                messages.error(request, error.messages[0])
            except ProtectedError:
                messages.error(request, "This record is in use. Remove or reassign related records first.")
            else:
                messages.success(request, "Record deleted.")
        return redirect("catalog-list", key=key)
    record = get_object_or_404(resource.model, pk=pk)
    return render(request, "common/delete.html", {
        "record": record, "back_route": "catalog-list", "back_arg": key,
    })
