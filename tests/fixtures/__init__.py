import json
import os
import pytest
import datetime

HERE = os.path.abspath(os.path.dirname(__file__))


@pytest.fixture(scope="function")
def event_data():
    with open(os.path.join(HERE, "event-data.json")) as o:
        return json.load(o)


@pytest.fixture(scope="function")
def event_list():
    with open(os.path.join(HERE, "event-list.json")) as o:
        return json.load(o)


@pytest.fixture(scope="function")
def event_map():
    with open(os.path.join(HERE, "event-map.json")) as o:
        return json.load(o)


@pytest.fixture(scope="function")
def event_map_source():
    with open(os.path.join(HERE, "event-map-source.xml")) as o:
        return o.read()


@pytest.fixture(scope="function")
def seat_map():
    with open(os.path.join(HERE, "seat-map.json")) as o:
        return json.load(o)


@pytest.fixture(scope="function")
def seat_map_source():
    with open(os.path.join(HERE, "seat-map-source.xml")) as o:
        return o.read()


@pytest.fixture(scope="session")
def skybox_inventory():
    with open(os.path.join(HERE, "skybox-inventory.json")) as o:
        return json.load(o)


@pytest.fixture(scope="session")
def event_map_33246():
    with open(os.path.join(HERE, "event-map-33246.xml")) as o:
        return o.read()


@pytest.fixture(scope="session")
def seat_map_10606():
    with open(os.path.join(HERE, "seat-map-10606.xml")) as o:
        return o.read()


@pytest.fixture(scope="session")
def seat_map_10606_avail():
    with open(os.path.join(HERE, "seat-map-10606-avail.xml")) as o:
        return o.read()


@pytest.fixture(scope="session")
def seat_map_10598():
    with open(os.path.join(HERE, "seat-map-10598.xml")) as o:
        return o.read()
