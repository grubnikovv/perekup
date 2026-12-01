"use client";

import { PageHeader } from "@/components/page-header";
import { PlansGrid } from "@/components/plans-grid";
import { Alert } from "@/components/ui/alert";

export default function PlansPage() {
  return (
    <>
      <PageHeader
        title="Тарифы"
        description="Бесплатно можно попробовать анализ на своих машинах. Выгодные машины, которые находит платформа, — ссылка на объявление, продавец и город — открываются на платных тарифах. Одна удачная сделка окупает подписку на годы вперёд."
      />
      <Alert variant="info" className="mb-4">
        Онлайн-оплата появится позже. Пока платный тариф подключает администратор сервиса по вашему ID — он указан в настройках.
      </Alert>
      <PlansGrid />
    </>
  );
}
