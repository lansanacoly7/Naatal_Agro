"""Planning : les tâches de l'exploitation."""
from rest_framework import serializers

from .models import Employee, Plot, Task
from .serializers import _FarmScopedSerializer
from .views import _FarmScopedViewSet


class TaskSerializer(_FarmScopedSerializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all(), allow_null=True, required=False)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True, default=None)
    plot = serializers.PrimaryKeyRelatedField(queryset=Plot.objects.all(), allow_null=True, required=False)
    plot_name = serializers.CharField(source='plot.name', read_only=True, default=None)

    class Meta:
        model = Task
        fields = ['id', 'title', 'due_date', 'status', 'priority', 'employee', 'employee_name', 'plot', 'plot_name',
                  'notes']

    def validate_employee(self, employee):
        return self._check_same_farm(employee, "Employé")

    def validate_plot(self, plot):
        return self._check_same_farm(plot, "Parcelle")


class TaskViewSet(_FarmScopedViewSet):
    model = Task
    serializer_class = TaskSerializer

    def get_queryset(self):
        return super().get_queryset().select_related('employee', 'plot')
