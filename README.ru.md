# Коллекция Ansible для CasperLab

[Релиз 1.0.0](CHANGELOG.md) · [Безопасность](SECURITY.md) · [MIT](LICENSE)

Коллекция `casperlab.cloud` позволяет получать сведения из [API кабинета](https://lk.casperlab.ru/docs/api), управлять питанием VPS и DNS, а также автоматически собирать список серверов для Ansible. Нужен ansible-core 2.19+ в Linux или Ubuntu под WSL. Отдельно устанавливать Python SDK не нужно.

## Установка и первый запуск

В каталоге с архивом выполните следующие команды.

```bash
ansible-galaxy collection install --offline ./casperlab-cloud-1.0.0.tar.gz
ansible-doc casperlab.cloud.vps_info
read -rsp 'API token: ' CASPERLAB_API_TOKEN
export CASPERLAB_API_TOKEN
```

Создайте токен с нужными правами в кабинете. Запускайте модули на управляющей машине с `hosts: localhost` и `connection: local`. Токен берётся из окружения машины, которая выполняет модуль. Не передавайте ключ на гостевые серверы.

В каталоге исходников или установленной коллекции можно выполнить следующие команды.

```bash
ansible-playbook -i localhost, examples/overview.yml
ansible-inventory -i examples/inventory.casperlab.yml --graph
ansible-playbook -i localhost, examples/power.yml --check -e target_vm_id=42
ansible-playbook -i localhost, examples/dns.yml --check -e target_domain_id=42 -e target_ipv4=192.0.2.10
unset CASPERLAB_API_TOKEN
```

Обзор требует прав `services:read`, `vps:read` и `domains:read`. Инвентарю достаточно `vps:read`. Замените идентификаторы на свои. Режим `--check` выполняет запросы чтения и показывает ожидаемые изменения. Для реальных изменений нужны соответствующие права записи.

## Модули

| Модуль | Назначение |
| --- | --- |
| `account_info` | ID, имя и баланс аккаунта, право `billing:read` |
| `service_info` | Список услуг со всех страниц |
| `domain_info` | До 500 последних доменов |
| `vps_info` | Список виртуальных машин |
| `vps_live_info` | Доступность, статус и время работы VPS |
| `vps_power` | Запуск, остановка и перезагрузка, право `vps:write` |
| `dns_record` | Управление A, AAAA, CNAME и TXT, право `domains:write` |

Для команд питания без `--check` требуется `confirm: true`. В примере это переменная `-e allow_power=true`. Запуск и остановка учитывают текущее состояние. Перезагрузка `restarted` выполняется при каждом вызове для работающей VPS. Модуль сообщает об отправке команды, готовность гостевой системы проверяйте отдельно.

Для замены DNS-записи укажите `previous_content` и новое `content`. Без предыдущего значения модуль добавит ещё одну запись, если это разрешено в зоне. При удалении должны совпадать тип, поддомен и содержимое. Для корня зоны используйте `@`. TTL задаётся в секундах от 60 до 604800, если зона поддерживает изменение. Значения TXT могут попасть в журналы, поэтому для конфиденциальных данных используйте Ansible Vault и `no_log: true`.

## Динамический инвентарь

Файл [inventory.casperlab.yml](examples/inventory.casperlab.yml) подключает плагин `casperlab.cloud.vps`. Группа `casperlab_vps` содержит узлы вида `casperlab_42`, а `ansible_host` получает IP машины. По умолчанию отбираются работающие VPS по сохранённому статусу в кабинете. Параметр `running_only: false` включает и другие состояния. Машины без подходящего IP пропускаются. Перед SSH-задачами проверьте список узлов и настройте доступ отдельно.

Локальные тесты запускаются командой `bash tests/check.sh` в корне исходников. Проверка реального API выполняется отдельно через `ansible-playbook -i localhost, tests/live.yml --check`.

## Управление услугами

Модуль `casperlab.cloud.service_manage` принимает `action: auto_renew` с полями `service_id` и `enabled` или `action: cancel` с `service_id` (services:write). Для `action: delete_vm` укажите `vm_id` (vps:write). Выполните `--check`, затем для применения повторите ID в `confirm_id`. [Предпросмотр отмены](examples/cancel-preview.yml).

Отмена услуги VPS уничтожает привязанную машину. Удаление VPS также может отменить услугу. Выберите одну операцию. Сначала проверьте расчёт возврата. После сетевого сбоя проверьте результат перед повтором.

## Операции в 1.0.0

[Каталог операций и прав токена](OPERATIONS.md) охватывает заказ VPS и смену тарифа, резервные копии, снапшоты, Firewall, базы и почту хостинга, домены, SSL, тикеты и вебхуки. Для записи подтвердите точное имя операции. Проверьте ID и стоимость перед заказом. Восстановление перезаписывает данные. После тайм-аута проверьте состояние до повтора. Ответы могут содержать секреты, не записывайте их в журнал.

Каждый запуск повторяет действие. Используйте условие when. В режиме проверки запись проверяется локально. GET и выполненный check_promo возвращают result.

 ```yaml
- name: Preview snapshot
  casperlab.cloud.cloud_operation:
    operation: create_snapshot
    params: {vm_id: 42, name: before}
    # confirmation: create_snapshot
  check_mode: true
  run_once: true
  delegate_to: localhost
  no_log: true
```

## Инфраструктура в 0.4.0

Добавлены 30 операций. В [каталоге](OPERATIONS.md) указаны параметры и права для мониторинга, дисков, IP и PTR, копий в другом дата-центре, управления оплатой услуг и проверки скидок. Для disk_quote укажите прибавку в ГБ, для grow_disk и grow_system_disk задайте итоговый размер. Расширение необратимо. set_alerts заменяет все пять настроек. Удаление диска и восстановление копии требуют confirm=true и подтверждения имени операции. Перед списанием проверьте цену, после сбоя проверьте состояние услуги.

```yaml
- name: Quote an additional disk
  casperlab.cloud.cloud_operation:
    operation: disk_quote
    params: {vm_id: 7, size_gb: 20}
  delegate_to: localhost
  run_once: true
```

## Управление VPS в 0.5.0

[Каталог](OPERATIONS.md) включает 18 новых операций. Перед переустановкой или Rescue выберите один источник из node_images или node_iso_images. Для клона и переустановки нужен публичный SSH-ключ или пароль. Переустановка уничтожает данные. Сброс сети и переустановка требуют confirm=true и имени операции. Сверяйте стоимость клона и хранения образа. Для set_speed скопируйте mbps, monthly и charge из одного предложения vps_traffic. Не записывайте в журнал пароли, user_data, вывод приложения или данные консоли.

vps_console возвращает console_url для входа через кабинет. Используйте Ansible Vault и no_log для секретов.

```yaml
- name: Inspect images
  casperlab.cloud.cloud_operation:
    operation: node_images
    params: {vm_id: 42}
  delegate_to: localhost
  run_once: true
```

## Хостинг в 0.6.0

Добавлены 84 маршрута. См. [каталог](OPERATIONS.md) для прав и параметров. Укажите service_id хостинга. Для записи повторите имя операции. Перед восстановлением явно выберите web, db, mail, cron и dns. Проверьте стоимость тарифа и опций. Git-деплой и загрузка могут перезаписать файлы. Используйте пути внутри web/. Файлы передаются в памяти, содержимое кодируется в base64. Временные ссылки и пароли храните вне журналов.

Для ответа на запись укажите return_result: true. Используйте no_log: true во всех задачах с секретами и файлами. В check mode скачивание по временным ссылкам пропускается.

 ```yaml
- name: Preview Git deployment
  casperlab.cloud.cloud_operation:
    operation: deploy_git
    params: {service_id: 7, domain: example.org}
  check_mode: true
  no_log: true
  delegate_to: localhost
  run_once: true
```

## Домены, мониторинг, финансы и поддержка в 0.7.0

В [каталог](OPERATIONS.md) добавлены 52 операции. Для записи укажите точное имя операции в подтверждении. Перед оплатой проверьте счёт и платёжный профиль. После тайм-аута проверьте invoice_status до повтора. Перенос домена и приватность WHOIS могут быть платными.

Для download_attachment используйте stored_name из сообщения. Скачивания в SDK возвращают base64. Архив download_ssl может содержать закрытый ключ. Для webhook_secret нужен доступ webhooks:write. Храните файлы и пароли вне журналов.

Для получения ответа на запись задайте return_result: true и защищайте задачу через no_log: true. Оплата требует confirmation: pay_invoice. Исключите повторное выполнение платежей при следующих запусках.

```yaml
- name: Read the site monitor
  casperlab.cloud.cloud_operation:
    operation: get_monitor
    params:
      service_id: 7
  register: site_status
  no_log: true
  run_once: true
  delegate_to: localhost
```
