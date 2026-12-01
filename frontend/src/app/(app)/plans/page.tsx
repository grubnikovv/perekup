"use client";

import { PageHeader } from "@/components/page-header";
import { PlansGrid } from "@/components/plans-grid";
import { Alert } from "@/components/ui/alert";

export default function PlansPage() {
  return (
    <>
      <PageHeader
        title="Тарифы"
        description="На любом тарифе, включая бесплатный, вы видите полную аналитику по каждой машине. Платные тарифы дают больше поисков, мгновенные уведомления, ИИ-анализ и работу в команде."
      />
      <Alert variant="info" className="mb-4">
        Онлайн-оплата появится позже. Пока платный тариф подключает администратор сервиса.
      </Alert>
      <PlansGrid />
    </>
  );
}
