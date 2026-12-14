"""Errors/warnings publishing without a running MQTT broker."""

import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from pytrms.clients.mqtt import MqttClient
from pytrms.errors import ErrorsNWarningsPublisher


@pytest.fixture
def client():
    client = Mock(spec=MqttClient)
    client.publish_with_ack.return_value.rc = 0
    return client


def test_constructor(client):
    publisher = ErrorsNWarningsPublisher(client, '/Subsystem')
    assert publisher.scope == 'Subsystem'
    assert publisher.errors_topic == 'Subsystem/Misc/Errors'
    assert publisher.warnings_topic == 'Subsystem/Misc/Warnings'
    with pytest.raises(TypeError):
        ErrorsNWarningsPublisher(client)
    with pytest.raises(TypeError):
        ErrorsNWarningsPublisher(client, None)
    with pytest.raises(TypeError):
        ErrorsNWarningsPublisher(None, 'Subsystem')
    with pytest.raises(ValueError):
        ErrorsNWarningsPublisher(client, '/')


@pytest.mark.parametrize('kind', ['error', 'warning'])
def test_mutations(client, kind):
    publisher = ErrorsNWarningsPublisher(client, 'Subsystem')
    set_value = getattr(publisher, f'set_{kind}')
    clear_value = getattr(publisher, f'clear_{kind}')
    topic = getattr(publisher, f'{kind}s_topic')
    assert not set_value('')
    assert not set_value(None)
    assert not clear_value('missing')
    client.publish_with_ack.assert_not_called()
    assert set_value('problem')
    assert not set_value('problem')
    assert client.publish_with_ack.call_count == 1
    args, kwargs = client.publish_with_ack.call_args
    assert args[0] == topic
    assert json.loads(args[1])['DataElement']['Value'] == ['problem']
    assert kwargs == {'qos': 1, 'retain': True}
    snapshot = getattr(publisher, f'{kind}s')
    snapshot.clear()
    assert getattr(publisher, f'{kind}s') == ['problem']
    assert clear_value('problem')
    assert json.loads(client.publish_with_ack.call_args.args[1])['DataElement']['Value'] == []


def test_replacement_snapshots(client):
    errors, warnings = ['error', 'error'], ['warning']
    publisher = ErrorsNWarningsPublisher(client, 'Subsystem')
    publisher.publish(errors, warnings)
    errors.clear()
    warnings.clear()
    assert publisher.errors == ['error']
    assert publisher.warnings == ['warning']
    assert client.publish_with_ack.call_count == 2
    publisher.publish(None, None)
    assert publisher.errors == publisher.warnings == []


def test_failed_publish(client):
    publisher = ErrorsNWarningsPublisher(client, 'Subsystem')
    client.publish_with_ack.return_value.rc = 4
    assert not publisher.set_error('problem')
    assert publisher.errors == ['problem']


def test_concurrent_updates_publish_latest_state_last(client):
    publisher = ErrorsNWarningsPublisher(client, 'Subsystem')
    with ThreadPoolExecutor(max_workers=4) as executor:
        assert all(executor.map(publisher.set_error, map(str, range(50))))
    payload = json.loads(client.publish_with_ack.call_args.args[1])
    assert payload['DataElement']['Value'] == publisher.errors
    assert len(publisher.errors) == 50


def test_clear_all(client):
    publisher = ErrorsNWarningsPublisher(client, 'Subsystem')
    publisher.set_error('error')
    publisher.clear_all()
    calls = client.publish_with_ack.call_args_list
    assert calls[-2].args == ('Subsystem/Misc/Errors', b'')
    assert calls[-1].args == ('Subsystem/Misc/Warnings', b'')
    assert calls[-1].kwargs == {'qos': 1, 'retain': True}

