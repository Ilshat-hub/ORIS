import requests

base_url = "http://127.0.0.1:5000"


def show(response):
    try:
        print(response.status_code, response.json())
    except ValueError:
        print(response.status_code, response.text)


# Создание заметок
a = requests.post(base_url + "/notes", json={"author": "Ivan", "text": "Привет"})
show(a)
b = requests.post(base_url + "/notes", json={"author": "Anna", "text": "Хороший день"})
show(b)
c = requests.post(base_url + "/notes", json={"author": "Ivan", "text": "Вторая запись"})
show(c)

# Ошибки при создании
show(requests.post(base_url + "/notes", json={"text": "Без автора"}))
show(requests.post(base_url + "/notes", data={"text": "Не JSON"}))

# Получение списка и заметки
show(requests.get(base_url + "/notes"))
if a.status_code == 201:
    note_id = a.json()["id"]
    show(requests.get(base_url + f"/notes/{note_id}"))

    # Полная и частичная замена
    show(requests.put(base_url + f"/notes/{note_id}",
                      json={"author": "Ivan", "text": "Изменённый текст"}))
    show(requests.put(base_url + f"/notes/{note_id}",
                      json={"author": "Ivan"}))
    show(requests.patch(base_url + f"/notes/{note_id}",
                        json={"text": "Только новый текст"}))

    # Лайк и удаление отдельной заметки
    show(requests.post(base_url + f"/notes/{note_id}/like"))
    show(requests.delete(base_url + f"/notes/{note_id}"))
    show(requests.get(base_url + f"/notes/{note_id}"))

# Фильтр, пагинация и сортировка
show(requests.get(base_url + "/notes", params={"author": "Ivan", "limit": 1, "offset": 0}))
show(requests.get(base_url + "/notes", params={"sort": "likes", "order": "desc"}))
show(requests.get(base_url + "/notes", params={"limit": "abc"}))
show(requests.get(base_url + "/notes", params={"sort": "date"}))

# Статистика и массовое удаление автора
show(requests.get(base_url + "/authors"))
show(requests.delete(base_url + "/notes", params={"author": "Anna"}))
show(requests.delete(base_url + "/notes", params={"author": "Nobody"}))
show(requests.delete(base_url + "/notes"))
show(requests.get(base_url + "/notes"))
