def test_school_questions_shared_between_teachers(client, teacher, make_teacher):
    second = make_teacher("bank-reader", "另一位教师")
    url = "/api/homework/shared-questions"
    payload = {"subject":"数学","grade":"六年级","questions":[{
        "stem":"3+2","answer":"5","score":3,"tags":["整数"],"source":"自编"
    }]}
    for _ in range(2):
        response = client.post(url, headers=teacher["headers"], json=payload)
        assert response.status_code==200,response.text
    items = client.get(url,headers=second["headers"]).json()["items"]
    assert len(items)==1 and items[0]["score"]==3 and items[0]["source"]=="自编"
    assert items[0]["subject"]=="数学" and items[0]["pool"]=="school"
    assert not items[0]["editable"]
    own=client.get(url,headers=teacher["headers"]).json()["items"][0]
    assert own["editable"]
    payload["previous"]=own
    payload["questions"][0]["stem"]="4+1"
    assert client.post(url, headers=teacher["headers"], json=payload).is_success
    assert client.post(url, headers=teacher["headers"], json=payload).status_code==409
    assert client.get(url,headers=second["headers"]).json()["items"][0]["stem"]=="4+1"
