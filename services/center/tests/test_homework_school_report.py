def test_school_totals_and_delegation(client, admin, teacher):
    api="/api/homework/report"
    data={"items":[{"set_id":"mock-set","class_name":"一班","subject":"数学","papers":3,"score":8.5,"maximum":12}]}
    for _ in range(2):
        assert client.post(api+"/sync",json=data,headers=admin["headers"]).is_success
    assert client.get(api,headers=admin["headers"]).json()["items"][0]["papers"]==3
    role=client.get(api,headers=teacher["headers"]).json()
    assert role["can_view"] is False and role["items"]==[]
    account=teacher["teacher"]["account"]
    assert client.post(api+"/lead",headers=admin["headers"],json={"account":account,"enabled":True}).is_success
    shared=client.get(api,headers=teacher["headers"]).json()
    assert shared["can_view"] and not shared["can_manage"] and shared["items"][0]["score"]==8.5
    assert client.post(api+"/lead",headers=admin["headers"],json={"account":account,"enabled":False}).is_success
    assert client.get(api,headers=teacher["headers"]).json()["items"]==[]
