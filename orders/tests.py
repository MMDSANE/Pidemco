from django.contrib.auth.models import Group, User
from rest_framework.test import APITestCase

from .models import Approval, WorkOrder, Workshop


class WorkflowTests(APITestCase):
    url = "/api/work-orders/"

    @classmethod
    def setUpTestData(cls):
        cls.shop = Workshop.objects.create(name="Assembly")
        for name, role in [("manager", "Administrator"), ("prod", "Production"),
                           ("qc", "Quality Control"), ("other", None)]:
            user = User.objects.create_user(name, password="example-pass")
            if role:
                user.groups.add(Group.objects.get(name=role))
            setattr(cls, name, user)

    def setUp(self):
        self.client.force_authenticate(self.manager)

    def create(self, *parents):
        data = {"title": "Cut", "workshop": self.shop.pk, "parents": list(parents)}
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "WAITING_FOR_PREDECESSOR" if parents
                         else "READY_FOR_PRODUCTION_APPROVAL")
        return response.data["id"]

    def patch(self, pk, code=400, **data):
        response = self.client.patch(f"{self.url}{pk}/", data, format="json")
        self.assertEqual(response.status_code, code, response.data)

    def approve(self, pk, stage, user, code=200):
        self.client.force_authenticate(user)
        response = self.client.post(f"{self.url}{pk}/{stage}/", {}, format="json")
        self.assertEqual(response.status_code, code, response.data)

    def test_graph(self):
        a = self.create()
        b = self.create(a)
        c = self.create(b)
        for parents in ([a], [c], [b, b]):
            self.patch(a, parents=parents)
        self.patch(c, parents=[], code=200)
        self.assertEqual(WorkOrder.objects.get(pk=c).status, WorkOrder.Status.READY)
        self.patch(a, parents=[c], code=200)
        self.assertEqual(WorkOrder.objects.get(pk=a).status, WorkOrder.Status.WAITING)

    def test_all_parents_required(self):
        a, b = self.create(), self.create()
        child = self.create(a, b)
        for parent in (a, b):
            self.approve(parent, "production", self.prod)
            self.approve(child, "production", self.prod, 400)
            self.approve(parent, "quality", self.qc)
        self.approve(child, "production", self.prod)
        self.approve(child, "quality", self.qc)
        detail = self.client.get(f"{self.url}{child}/").data
        self.assertEqual(detail["status"], "COMPLETED")
        history = self.client.get(f"{self.url}{child}/history/").data
        self.assertEqual(history, detail["approvals"])
        self.assertEqual([row["user"] for row in history], [self.prod.pk, self.qc.pk])

    def test_sequence_and_duplicates(self):
        pk = self.create()
        self.approve(pk, "quality", self.qc, 400)
        self.approve(pk, "production", self.manager)
        self.approve(pk, "production", self.prod, 400)
        self.approve(pk, "quality", self.manager, 400)
        self.approve(pk, "quality", self.qc)
        self.approve(pk, "quality", self.qc, 400)
        self.assertEqual(Approval.objects.count(), 2)

    def test_immutable(self):
        pk = self.create()
        self.patch(pk, status="COMPLETED")
        self.approve(pk, "production", self.manager)
        self.patch(pk, title="New")
        self.patch(pk, parents=[])
        self.assertEqual(self.client.delete(f"{self.url}{pk}/").status_code, 405)

    def test_permissions(self):
        pk = self.create()
        self.approve(pk, "production", self.qc, 403)
        self.approve(pk, "quality", self.prod, 403)
        self.patch(pk, code=403, title="Other")
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_jwt_and_search(self):
        self.create()
        self.client.force_authenticate(None)
        tokens = self.client.post("/api/token/", {"username": "prod", "password": "example-pass"}).data
        token = self.client.post("/api/token/refresh/", {"refresh": tokens["refresh"]}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(self.client.get(self.url + "?search=cut").data["count"], 1)
        self.assertEqual(self.client.get(self.url + "?status=COMPLETED").data["count"], 0)

    def test_admin_read_only(self):
        pk = self.create()
        self.manager.is_staff = self.manager.is_superuser = True
        self.manager.save()
        self.client.force_login(self.manager)
        for path in (f"workorder/{pk}/change", f"workorder/{pk}/delete", "approval/add"):
            self.assertEqual(self.client.post(f"/admin/orders/{path}/", {}).status_code, 403)
