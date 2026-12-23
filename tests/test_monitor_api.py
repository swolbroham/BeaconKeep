import pytest
from app.main import app
from fastapi.testclient import TestClient
from app.db.session import engine, get_db
from sqlalchemy.orm import Session
from app.models.monitor import Monitor
from sqlalchemy import func, select, delete
from datetime import datetime



# Create a local isolated database session
@pytest.fixture
def db_session():
    connection = engine.connect() # connect to the engine created in session.py 
    trans = connection.begin() # begin the one-unit transaction
    session = Session(
        bind = connection, join_transaction_mode="create_savepoint"
    )

    try: 
        yield session
    finally: 
        session.close()
        trans.rollback()
        connection.close()

# Create a test client to run request actions (get, post)
@pytest.fixture
def client(db_session):
    def override_get_db():
        return db_session
    
    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        del app.dependency_overrides[get_db]

# delete all monitors that exist within the test session
@pytest.fixture
def empty_monitor_table(db_session):
    db_session.execute(delete(Monitor))

def create_monitors(db_session, count: int):
    '''
    Helper function: create_monitors
    Description: Creates an array of monitors for testing
    Parameters:
        db_session - pytest db fixture
        count - number of monitors to create
    
    '''
    monitors = []
    urls = [
        f"https://example.com/monitor-{i}/health"
        for i in range(1,count+1)
    ]
    for url in urls:
        monitor = Monitor(
            url= url
        )
        monitors.append(monitor)
        db_session.add(monitor)
    db_session.flush()

    return monitors


# return Monitor count
def count_monitors(db_session):
    return db_session.scalar(select(func.count()).select_from(Monitor))

# Before adding transactional features
def test_create_monitor_returns_saved_monitor(client, db_session):
    response = client.post(
        "/monitors",
        json= {"url": "https://example.com/health"},
        )
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body['id'], int) # checks for if the id is an int
    assert body['url'] == "https://example.com/health"
    assert body['name'] is None
    assert body['is_enabled'] is True
    assert body['check_interval_seconds'] == 60
    assert body['timeout_seconds'] == 5
    assert body['expected_status_code'] == 200
    assert body['created_at'] is not None
    assert body['updated_at'] is not None
    assert db_session.get(Monitor ,body['id']) is not None


def test_create_monitor_preserves_custom_configuration(client, db_session):
    custom_valid_json = {
            "url": "https://example.com/payments/health",
            "name" : "Payments API",
            "check_interval_seconds": 120,
            "timeout_seconds" : 10,
            "expected_status_code" : 204,
            "is_enabled" : False
            }
    
    response = client.post(
        "/monitors",
        json= custom_valid_json 
        )

    
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body['id'], int) # checks for if the id is an int
    assert body['url'] == custom_valid_json['url']
    assert body['name'] == custom_valid_json['name']
    assert body['is_enabled'] is custom_valid_json['is_enabled']
    assert body['check_interval_seconds'] == 120
    assert body['timeout_seconds'] == 10
    assert body['expected_status_code'] == 204
    assert body['created_at'] is not None
    assert body['updated_at'] is not None
    saved_monitor = db_session.get(Monitor ,body['id']) # manual retrieval for testing
    assert saved_monitor is not None
    assert saved_monitor.url == custom_valid_json['url']
    assert saved_monitor.name == custom_valid_json['name']
    assert saved_monitor.is_enabled is custom_valid_json['is_enabled']
    assert saved_monitor.check_interval_seconds == 120
    assert saved_monitor.timeout_seconds == 10
    assert saved_monitor.expected_status_code == 204

# ------------------------------------------------------------------------------------
## Testing fail safes all code below expect 422 
# ------------------------------------------------------------------------------------

def test_create_monitor_rejects_interval_below_minimum(client, db_session):
    count_before = count_monitors(db_session)
    response = client.post(
        "/monitors",
        json = {
            "url": "https://example.com/health",
            "name": "custom_test_case",
            "is_enabled": False,
            "check_interval_seconds": 4,
            },
    )
    count_after = count_monitors(db_session)
    assert response.status_code == 422
    assert count_before == count_after

def test_create_monitor_rejects_missing_url(client, db_session):
    count_before = count_monitors(db_session)
    response = client.post(
        "/monitors",
        json = {},
    )
    count_after = count_monitors(db_session)
    assert response.status_code == 422
    assert count_before == count_after

def test_create_monitor_rejects_invalid_url(client, db_session):
    count_before = count_monitors(db_session)
    response = client.post(
        "/monitors",
        json = {
            "url" : "not-a-real-urlDOTcom"
        }
    )
    count_after = count_monitors(db_session)
    assert response.status_code == 422
    assert count_before == count_after

def test_create_monitor_rejects_timeout_equal_to_interval(client, db_session):
    count_before = count_monitors(db_session)
    response = client.post(
        "/monitors",
        json = {
            "url" : "https://example.com/health",
            "check_interval_seconds" : 60,
            "timeout_seconds" : 60,
        }
    )
    count_after = count_monitors(db_session)
    assert count_before == count_after
    assert response.status_code == 422


def test_create_monitor_rejects_default_timeout_equal_to_interval(client, db_session):
    count_before = count_monitors(db_session)
    response = client.post(
        "/monitors",
        json = {
            "url" : "https://example.com/health",
            "check_interval_seconds" : 5,
        }
    )
    count_after = count_monitors(db_session)
    assert response.status_code == 422
    assert count_before == count_after


# ------------------------------------------------------------------------------------
## Testing get requests for read_monitor
# ------------------------------------------------------------------------------------

def test_get_monitor_returns_404_when_missing(client, db_session):
    #arrange - db does not have value from index (n)
    monitor = Monitor(url = "https://example.com/health")
    db_session.add(monitor)
    db_session.flush()
    missing_id = monitor.id
    db_session.delete(monitor)
    db_session.flush()
    response = client.get(f"/monitors/{missing_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Monitor not found"}

def test_get_monitor_returns_200_when_existing(client, db_session):
    monitor = Monitor(
        url= "https://example.com/payments/health",
        name= "Payments API",
        check_interval_seconds= 120,
        timeout_seconds= 10,
        expected_status_code= 204,
        is_enabled= False
    )
    db_session.add(monitor)
    db_session.flush()
    existing_id = monitor.id

    response = client.get(f"/monitors/{existing_id}")
    assert response.status_code == 200
    body = response.json()
    assert body['id'] == existing_id
    assert body['url'] == monitor.url
    assert body['name'] == monitor.name
    assert body['is_enabled'] is monitor.is_enabled
    assert body['check_interval_seconds'] == monitor.check_interval_seconds
    assert body['timeout_seconds'] == monitor.timeout_seconds
    assert body['expected_status_code'] == monitor.expected_status_code
    assert datetime.fromisoformat(body['created_at']) == monitor.created_at
    assert datetime.fromisoformat(body['updated_at']) == monitor.updated_at


def test_get_monitor_rejects_non_integer_id(client):
    response = client.get("/monitors/abc")
    assert response.status_code == 422

def test_get_monitor_does_not_modify_data(client, db_session):
    monitor = Monitor(
        url= "https://example.com/payments/health",
        name= "Payments API",
        check_interval_seconds= 120,
        timeout_seconds= 10,
        expected_status_code= 204,
        is_enabled= False
    )
    db_session.add(monitor)
    db_session.flush()

    monitor_updated_at = monitor.updated_at
    monitor_count = count_monitors(db_session)
    monitor_id = monitor.id

    response = client.get(f'/monitors/{monitor_id}')
    assert response.status_code == 200
    db_session.refresh(monitor)
    body = response.json()
    assert monitor_updated_at == monitor.updated_at
    assert monitor_count == count_monitors(db_session)

# ------------------------------------------------------------------------------------
## Testing get requests for read_monitors
# ------------------------------------------------------------------------------------

def test_list_monitors_returns_records_in_id_order(client, db_session, empty_monitor_table):
    monitor1 = Monitor(
        url= "https://example.com/payments/health"
    )
    monitor2 = Monitor(
        url= "https://example.com/orders/health"
    )
    monitor3 = Monitor(
        url= "https://example.com/users/health"
    )
    db_session.add(monitor1)
    db_session.add(monitor2)
    db_session.add(monitor3)
    db_session.flush()

    expected_ids = [monitor1.id, monitor2.id, monitor3.id]
    # ensure the values are sorted
    sorted_expected_ids = sorted(expected_ids)

    response = client.get("/monitors")
    assert response.status_code == 200
    body = response.json()
    actual_ids = [monitor['id'] for monitor in body]
    assert actual_ids == sorted_expected_ids
    

def test_list_monitors_applies_limit_and_offset(client, db_session, empty_monitor_table):
    monitor1 = Monitor(
        url= "https://example.com/payments/health"
    )
    monitor2 = Monitor(
        url= "https://example.com/orders/health"
    )
    monitor3 = Monitor(
        url= "https://example.com/users/health"
    )
    monitor4 = Monitor(
        url= "https://example.com/profile/health"
    )

    db_session.add(monitor1)
    db_session.add(monitor2)
    db_session.add(monitor3)
    db_session.add(monitor4)
    db_session.flush()

    response = client.get("/monitors", params = {"limit":2, "offset": 1})
    assert response.status_code == 200

    expected_ids = [monitor2.id, monitor3.id]
    sorted_expected_ids = sorted(expected_ids)
    body = response.json()
    actual_ids = [monitor['id'] for monitor in body]
    assert actual_ids == sorted_expected_ids

def test_list_monitors_uses_default_limit(client, db_session, empty_monitor_table):
    monitors = create_monitors(db_session, count = 11)
    response = client.get("/monitors")
    assert response.status_code == 200
    body = response.json()
    sorted_expected_ids = sorted([monitor.id for monitor in monitors[0:10]])
    actual_ids = [monitor['id'] for monitor in body]
    assert actual_ids == sorted_expected_ids


# ------------------------------------------------------------------------------------
## Testing patch behaviors from update_monitor
# ------------------------------------------------------------------------------------

def test_update_monitor_changes_only_supplied_fields(client, db_session):
    # Arrange - Set a monitor in the db
    monitor_data = {
        "url": "https://example.com/payments/health",
        "name": "Payments API",
        "check_interval_seconds": 120,
        "timeout_seconds": 10,
        "expected_status_code": 204,
        "is_enabled": False
        }
    monitor = Monitor(**monitor_data)
    db_session.add(monitor)
    db_session.flush()
    payload = {
        "is_enabled" : True
    }
    expected_id = monitor.id
    # Act - Send a patch to update the current monitor data/information
    response = client.patch(f"/monitors/{expected_id}",json = payload)

    # Assert - Test for change while others still retaining the same information
    assert response.status_code == 200
    db_session.refresh(monitor)
    body = response.json()
    assert body['id'] == expected_id
    assert body['url'] == monitor_data['url']
    assert body['name'] == monitor_data['name']
    assert body['is_enabled'] is True
    assert body['check_interval_seconds'] == monitor_data['check_interval_seconds']
    assert body['timeout_seconds'] == monitor_data['timeout_seconds']
    assert body['expected_status_code'] == monitor_data['expected_status_code']
    

def test_update_monitor_rejects_conflicting_configuration(client, db_session):
    # Arrange
    monitor_data = {
        "name": "Original Users API",
        "url": "https://example.com/users/health",
        "check_interval_seconds": 60,
        "timeout_seconds": 10
    }
    monitor = Monitor(**monitor_data)

    db_session.add(monitor)
    db_session.flush()
    current_num_monitors = count_monitors(db_session)
    payload = {
        "name":"Updated Users API",
        "timeout_seconds": 60
    }
    expected_id = monitor.id
    # Act
    response = client.patch(f"/monitors/{expected_id}",json = payload)

    # Assert
    assert response.status_code == 422
    db_session.refresh(monitor)
    body = response.json()
    assert body['detail'] == "Update would result in an invalid monitor configuration."
    assert monitor.id == expected_id
    assert monitor.timeout_seconds == monitor_data["timeout_seconds"]
    assert monitor.check_interval_seconds == monitor_data["check_interval_seconds"]
    assert monitor.url == monitor_data["url"]
    assert monitor.name == monitor_data["name"]
    assert count_monitors(db_session) == current_num_monitors


    

def test_update_monitor_returns_404_when_missing(client, db_session, empty_monitor_table):
    num_monitors = count_monitors(db_session)
    payload = {
        "name": "test failed monitor",
        "url" : "https://example.com/fail/health"
    }
    response = client.patch(f"/monitors/3", json = payload)

    assert response.status_code == 404
    body = response.json()
    assert body["detail"] == "Monitor not found"
    assert num_monitors == count_monitors(db_session)

# ------------------------------------------------------------------------------------
## Testing delete behaviors from delete_monitor
# ------------------------------------------------------------------------------------

def test_delete_monitor_removes_existing_monitor(client, db_session, empty_monitor_table):
    # Arrange - clear and populate db with a monitor
    monitor_data = {
        "name": "Original Users API",
        "url": "https://example.com/users/health",
        "check_interval_seconds": 60,
        "timeout_seconds": 10
    }
    monitor = Monitor(**monitor_data)
    db_session.add(monitor)
    db_session.commit()
    test_num = count_monitors(db_session)
    test_id = monitor.id

    # Act
    response = client.delete(f"/monitors/{test_id}")
    actual_num = count_monitors(db_session)
    # Assert - Check for status code and that the monitor has deleted
    assert response.status_code == 204
    assert test_num -1 == actual_num # checks for removal of the monitor
    content = response.content
    assert content == b""

    # checking if monitor exists in the db
    assert client.get(f"/monitors/{test_id}").status_code == 404

def test_delete_monitor_returns_404_when_missing(client, db_session, empty_monitor_table):
    # Arrange
    test_num = count_monitors(db_session)

    # Act
    response = client.delete(f"/monitors/{1}")
    actual_num = count_monitors(db_session)
    
    # Assert
    assert response.status_code == 404
    body = response.json()
    assert body["detail"] == "Monitor not found"
    assert actual_num == test_num

def test_delete_monitor_rejects_non_integer_id(client, db_session, empty_monitor_table):
    # Arrange
    test_num = count_monitors(db_session)
    faux_id = 'abc'

    # Act
    response = client.delete(f"/monitors/{faux_id}")
    actual_num = count_monitors(db_session)

    # Assert
    assert response.status_code == 422
    assert actual_num == test_num

def test_delete_monitor_preserves_other_monitors(client, db_session, empty_monitor_table):
    # Arrange
    monitors = create_monitors(db_session,3) # list of monitors created and added
    id_to_be_removed = monitors[1].id # middle id
    num_monitors = count_monitors(db_session)

    # Act
    response = client.delete(f"/monitors/{id_to_be_removed}")
    actual_monitors = count_monitors(db_session)

    # Assert
    assert response.status_code == 204 # successful deletion
    assert actual_monitors == num_monitors-1 # verify remaining count

        # checking if monitors ids have been changed
    assert client.get(f"/monitors/{monitors[0].id}").status_code == 200
    assert client.get(f"/monitors/{monitors[2].id}").status_code == 200

        # checking if deleted monitor no longer exists
    assert client.get(f"/monitors/{id_to_be_removed}").status_code == 404