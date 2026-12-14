"""Publish the retained errors and warnings of a single MQTT subsystem."""

import json
from collections.abc import Iterable
from threading import RLock

from .clients import mqtt


class ErrorsNWarningsPublisher:
    """Maintain errors/warnings on ``<scope>/Misc/Errors`` and ``Warnings``.

    Publishing queues retained QoS 1 messages without waiting for PUBACK, so
    methods can also be called from MQTT callbacks. Mutation methods return
    False for unchanged state or a rejected publish; publish exceptions propagate.

    Payloads use the client's DataElement envelope with a STRING array Value.
    """

    def __init__(self, client: mqtt.MqttClient, scope: str):
        if client is None:
            raise TypeError('client must not be None')
        if not isinstance(scope, str):
            raise TypeError('scope must be a string')
        scope = scope.lstrip('/')
        if not scope:
            raise ValueError('scope must not be empty')

        self._client = client
        self._scope = scope
        self._gate = RLock()
        self._errors = set()
        self._warnings = set()

    @property
    def scope(self):
        return self._scope

    @property
    def errors_topic(self):
        return f'{self.scope}/Misc/Errors'

    @property
    def warnings_topic(self):
        return f'{self.scope}/Misc/Warnings'

    @property
    def errors(self):
        """A snapshot of the current errors."""
        with self._gate:
            return sorted(self._errors)

    @property
    def warnings(self):
        """A snapshot of the current warnings."""
        with self._gate:
            return sorted(self._warnings)

    def _publish(self, topic, values):
        payload = json.dumps({
            'DataElement': {
                'Datatype': 'STRING',
                'Index': -1,
                'Value': sorted(values),
                'Unit': '-',
            },
        })
        return self._client.publish_with_ack(topic, payload, qos=1, retain=True)

    def _mutate(self, kind, value, adding):
        with self._gate:
            values = getattr(self, f'_{kind}s')
            topic = getattr(self, f'{kind}s_topic')
            if adding:
                if not value or value in values:
                    return False
                values.add(value)
            else:
                if value not in values:
                    return False
                values.remove(value)
            # Keep enqueueing inside the lock so older state cannot overtake
            # a newer snapshot on the broker.
            return self._publish(topic, values).rc == 0

    def set_error(self, error: str) -> bool:
        """Add an error and republish, unless it is empty or already present."""
        return self._mutate('error', error, True)

    def clear_error(self, error: str) -> bool:
        """Remove an error and republish if it was present."""
        return self._mutate('error', error, False)

    def set_warning(self, warning: str) -> bool:
        """Add a warning and republish, unless it is empty or already present."""
        return self._mutate('warning', warning, True)

    def clear_warning(self, warning: str) -> bool:
        """Remove a warning and republish if it was present."""
        return self._mutate('warning', warning, False)

    def publish(self, errors: Iterable[str] | None, warnings: Iterable[str] | None):
        """Replace both collections and republish both topics, even if unchanged."""
        errors = set(errors) if errors is not None else set()
        warnings = set(warnings) if warnings is not None else set()
        with self._gate:
            self._errors = errors
            self._warnings = warnings
            self._publish(self.errors_topic, self._errors)
            self._publish(self.warnings_topic, self._warnings)

    def clear_all(self):
        """Clears all retained errors and warnings."""
        with self._gate:
            self._client.publish_with_ack(self.errors_topic, b'', qos=1, retain=True)
            self._client.publish_with_ack(self.warnings_topic, b'', qos=1, retain=True)

