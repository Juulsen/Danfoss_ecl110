"""Coordinator contracts using minimal HA/client stubs, no live hardware."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'danfoss_ecl110_modbus'
PREFIX='ecl_contract'
pkg=types.ModuleType(PREFIX);pkg.__path__=[str(ROOT)];sys.modules[PREFIX]=pkg
# Only supply the external interfaces used by coordinator.py.
class Generic:
    @classmethod
    def __class_getitem__(cls,item):return cls
    def async_set_updated_data(self,data):self.data=data
    async def async_shutdown(self):return None
for name in ['homeassistant','homeassistant.config_entries','homeassistant.core','homeassistant.helpers','homeassistant.helpers.update_coordinator']:
    sys.modules.setdefault(name,types.ModuleType(name))
sys.modules['homeassistant.config_entries'].ConfigEntry=Generic
sys.modules['homeassistant.core'].HomeAssistant=Generic
sys.modules['homeassistant.core'].Event=object
const_mod=types.ModuleType('homeassistant.const')
const_mod.EVENT_HOMEASSISTANT_STOP='homeassistant_stop'
sys.modules['homeassistant.const']=const_mod
uc=sys.modules['homeassistant.helpers.update_coordinator'];uc.DataUpdateCoordinator=Generic;uc.UpdateFailed=type('UpdateFailed',(Exception,),{})
from datetime import timedelta
c=types.ModuleType(PREFIX+'.const')
for key,val in {'APPLICATION_ALL':'all','DEFAULT_POLL_REGISTER_KEYS':('temperature_s1',),'DEFAULT_SCAN_INTERVAL':timedelta(seconds=15),'DOMAIN':'danfoss_ecl110_modbus','MAX_READ_BLOCK_SIZE':16}.items():setattr(c,key,val)
sys.modules[c.__name__]=c
m=types.ModuleType(PREFIX+'.modbus_client');m.Ecl110ModbusClient=object;m.EclModbusError=type('EclModbusError',(Exception,),{});sys.modules[m.__name__]=m
spec=importlib.util.spec_from_file_location(PREFIX+'.coordinator',ROOT/'coordinator.py');co=importlib.util.module_from_spec(spec);sys.modules[spec.name]=co;spec.loader.exec_module(co)

class Client:
    device_id=5
    def __init__(self):self.writes=[];self.other=43
    async def async_read_holding_registers(self,**kw):return [self.other]
    async def async_write_holding_register(self,*,address,value):self.writes.append((address,value));return value

def coordinator(app='130'):
    c=object.__new__(co.Ecl110DataUpdateCoordinator);c.client=Client();c.application=app;c.data={'registers':{'temperature_s1':100}};c._operation_lock=asyncio.Lock();c.last_update_success=True;return c

class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_expansion_requires_explicit_application(self):
        for app in (None,'116'):
            c=coordinator(app)
            with self.assertRaises(ValueError):await c.async_write_register('heating_curve_slope',7)
            self.assertEqual(c.client.writes,[])

    async def test_flow_cross_limit(self):
        c=coordinator()
        with self.assertRaises(ValueError):await c.async_write_register('flow_temperature_min',44)
        self.assertEqual(c.client.writes,[])
        await c.async_write_register('flow_temperature_min',25)
        self.assertEqual(c.data['registers']['flow_temperature_min'],25)
        self.assertEqual(c.data['registers']['temperature_s1'],100)

    async def test_write_waits_for_poll_operation(self):
        c=coordinator()
        await c._operation_lock.acquire()
        task=asyncio.create_task(c.async_write_register('heating_curve_slope',7))
        await asyncio.sleep(0)
        self.assertEqual(c.client.writes,[])
        c._operation_lock.release()
        await task
        self.assertEqual(c.client.writes,[(11174,7)])

    async def test_valve_output_read_merges_and_stamps(self):
        c=coordinator()
        c._valve_fast_poll_failure_logged=False
        c.last_update_success=True
        c.async_update_listeners=lambda: None
        installed={}
        async def read(**kw):
            self.assertEqual((kw['address'], kw['count']), (4100, 2))
            # A full scan can replace the payload while this read is in flight.
            installed['data']={
                'registers': {
                    'temperature_s1': 100,
                    'temperature_s3': 447,
                    'desired_s3': 450,
                    'pump_state': 1,
                    'desired_mode': 2,
                    'heating_curve_slope': 7,
                },
                'device_id': 5,
                'application': '130',
            }
            c.data=installed['data']
            return [1, 0]
        c.client.async_read_holding_registers=read
        await c._async_sample_valve_outputs()
        self.assertIs(c.data, installed['data'])
        self.assertIs(c.data['registers'], installed['data']['registers'])
        landed=c.data
        self.assertEqual(landed['registers']['valve_open_signal'], 1)
        self.assertEqual(landed['registers']['valve_close_signal'], 0)
        self.assertEqual(landed['registers']['temperature_s1'], 100)
        self.assertEqual(landed['registers']['temperature_s3'], 447)
        self.assertEqual(landed['registers']['desired_s3'], 450)
        self.assertEqual(landed['registers']['pump_state'], 1)
        self.assertEqual(landed['registers']['desired_mode'], 2)
        self.assertEqual(landed['registers']['heating_curve_slope'], 7)
        self.assertIsInstance(landed['valve_output_sampled_at'], float)

    async def test_fast_poll_keeps_regular_data_and_scan_time(self):
        """A 5 s valve sample must not drop other registers or reset the scan."""
        c=coordinator()
        c.update_interval=timedelta(seconds=15)
        c._valve_fast_poll_failure_logged=False
        c.last_update_success=True
        c.data={
            'registers': {
                'temperature_s1': 100,
                'temperature_s3': 447,
                'desired_s3': 450,
                'pump_state': 1,
                'desired_mode': 2,
            },
            'device_id': 5,
            'application': '130',
        }
        clock={'now': 5.0}
        next_full_scan=[15.0]
        resets=[]

        def async_set_updated_data(data):
            # Home Assistant cancels the pending refresh and schedules a new
            # one update_interval from now. That is what starved the full scan.
            resets.append(clock['now'])
            next_full_scan[0]=clock['now']+c.update_interval.total_seconds()
            c.data=data

        notified=[]
        data=c.data
        registers=data['registers']
        c.async_set_updated_data=async_set_updated_data
        c.async_update_listeners=lambda: notified.append(dict(c.data['registers']))

        async def read(**kw):
            self.assertEqual((kw['address'], kw['count']), (4100, 2))
            return [0, 1]
        c.client.async_read_holding_registers=read

        await c._async_sample_valve_outputs()

        self.assertEqual(resets, [])
        self.assertEqual(next_full_scan[0], 15.0)
        self.assertEqual(c.update_interval, timedelta(seconds=15))
        registers=c.data['registers']
        self.assertEqual(registers['temperature_s1'], 100)
        self.assertEqual(registers['temperature_s3'], 447)
        self.assertEqual(registers['desired_s3'], 450)
        self.assertEqual(registers['pump_state'], 1)
        self.assertEqual(registers['desired_mode'], 2)
        self.assertEqual(registers['valve_open_signal'], 0)
        self.assertEqual(registers['valve_close_signal'], 1)
        self.assertIs(c.data, data)
        self.assertIs(c.data['registers'], registers)
        self.assertEqual(notified, [registers])
        self.assertTrue(c.last_update_success)

    async def test_fast_poll_does_not_mark_a_failed_full_read_fresh(self):
        c=coordinator()
        c._valve_fast_poll_failure_logged=False
        c.last_update_success=False
        c.data={'registers': {'temperature_s1': 100, 'desired_s3': 450}}
        reads=[]
        notified=[]
        c.async_update_listeners=lambda: notified.append(True)

        async def read(**kw):
            reads.append(kw)
            return [1, 0]
        c.client.async_read_holding_registers=read

        await c._async_sample_valve_outputs()
        self.assertEqual(reads, [])
        self.assertEqual(notified, [])
        self.assertFalse(c.last_update_success)
        self.assertEqual(c.data['registers']['desired_s3'], 450)
        self.assertNotIn('valve_open_signal', c.data['registers'])

    async def test_fast_poll_failure_warns_once_and_keeps_data(self):
        c=coordinator()
        c._valve_fast_poll_failure_logged=False
        c.data={'registers': {'temperature_s3': 447, 'desired_s3': 450}}
        error=sys.modules['ecl_contract.modbus_client'].EclModbusError('gateway busy')

        async def read(**kw):
            raise error
        c.client.async_read_holding_registers=read

        with self.assertLogs(co._LOGGER, level='WARNING') as first:
            await c._async_sample_valve_outputs()
        self.assertIn('4100', first.output[0])
        self.assertEqual(c.data['registers']['desired_s3'], 450)
        self.assertEqual(c.data['registers']['temperature_s3'], 447)

        with self.assertNoLogs(co._LOGGER, level='WARNING'):
            await c._async_sample_valve_outputs()

    async def test_first_refresh_does_not_start_the_fast_poll(self):
        c=coordinator()
        c.async_contexts=lambda: ()
        c._fast_poll_task=None
        c.update_interval=timedelta(seconds=15)
        c.hass=None
        c.config_entry=None
        data=await c._async_update_data()
        self.assertIsNone(c._fast_poll_task)
        self.assertEqual(data['registers']['temperature_s1'], 43)
        self.assertNotIn('valve_open_signal', data['registers'])

    def test_fast_poll_is_a_config_entry_background_task(self):
        c=coordinator()
        c.update_interval=timedelta(seconds=15)
        c._fast_poll_task=None
        started=[]

        class Hass:
            def async_create_task(self, coro, *args, **kwargs):
                coro.close()
                raise AssertionError('hass.async_create_task blocks startup')

        class Entry:
            def async_create_background_task(self, hass, target, name, eager_start=True):
                started.append((name, eager_start, hass))
                target.close()
                class Task:
                    def done(self):
                        return False
                    def cancel(self, *_args):
                        return None
                return Task()

        c.hass=Hass()
        c.config_entry=Entry()
        c.start_valve_fast_poll()
        self.assertEqual(len(started), 1)
        self.assertEqual(started[0][0], 'ECL110 valve output poll')
        self.assertIs(started[0][2], c.hass)
        self.assertIsNotNone(c._fast_poll_task)

    async def test_shutdown_cancels_the_fast_poll(self):
        c=coordinator()
        cancelled=[]

        class Task:
            def done(self):
                return False
            def cancel(self, *_args):
                cancelled.append(True)

        c._fast_poll_task=Task()
        closed=[]

        async def close():
            closed.append(True)
        c.client.async_close=close
        await c.async_shutdown()
        self.assertEqual(cancelled, [True])
        self.assertIsNone(c._fast_poll_task)
        self.assertEqual(closed, [True])

    async def test_homeassistant_stop_ends_the_fast_poll_loop(self):
        c=coordinator()
        c._fast_poll_stopping=False
        c._valve_outputs_requested=lambda: False
        old=co.VALVE_FAST_POLL_SECONDS
        co.VALVE_FAST_POLL_SECONDS=30
        task=asyncio.create_task(c._async_fast_poll_loop())
        c._fast_poll_task=task
        await asyncio.sleep(0)
        self.assertFalse(task.done())
        try:
            await c._async_on_homeassistant_stop(None)
            self.assertTrue(task.done())
            self.assertTrue(task.cancelled())
        finally:
            co.VALVE_FAST_POLL_SECONDS=old
            if not task.done():
                task.cancel()

    async def test_cancelled_fast_poll_does_not_keep_running(self):
        c=coordinator()
        c._fast_poll_stopping=False
        c._valve_outputs_requested=lambda: False
        old=co.VALVE_FAST_POLL_SECONDS
        co.VALVE_FAST_POLL_SECONDS=30
        task=asyncio.create_task(c._async_fast_poll_loop())
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(task.cancelled())
        co.VALVE_FAST_POLL_SECONDS=old

    def test_stop_listener_uses_homeassistant_stop(self):
        c=coordinator()
        c.update_interval=timedelta(seconds=15)
        c._fast_poll_task=None
        heard={}

        class Bus:
            def async_listen(self, event, callback):
                heard['event']=event
                heard['callback']=callback
                return lambda: heard.setdefault('unsub', True)

        class Hass:
            bus=Bus()
            def async_create_task(self, coro, *args, **kwargs):
                coro.close()
                raise AssertionError('hass.async_create_task blocks startup')

        class Entry:
            def async_create_background_task(self, hass, target, name, eager_start=True):
                target.close()
                class Task:
                    def done(self):
                        return False
                    def cancel(self, *_args):
                        return None
                return Task()

        c.hass=Hass()
        c.config_entry=Entry()
        c.start_valve_fast_poll()
        self.assertEqual(heard['event'], 'homeassistant_stop')
        self.assertIs(heard['callback'].__self__, c)
        self.assertIs(
            heard['callback'].__func__,
            co.Ecl110DataUpdateCoordinator._async_on_homeassistant_stop,
        )

    async def test_version_comes_from_the_integration_loader(self):
        source=(ROOT/'coordinator.py').read_text()
        self.assertNotIn('read_text', source)

        class Integration:
            version='9.9.9'

        async def getter(hass, domain):
            self.assertIs(hass, sentinel)
            self.assertEqual(domain, 'danfoss_ecl110_modbus')
            return Integration()

        loader=types.ModuleType('homeassistant.loader')
        loader.async_get_integration=getter
        sys.modules['homeassistant.loader']=loader
        sentinel=object()
        with self.assertLogs(co._LOGGER, level='WARNING') as caught:
            version=await co.async_integration_version(sentinel)
            await co.async_log_integration_version(sentinel)
        self.assertEqual(version, '9.9.9')
        self.assertIn('9.9.9', caught.output[0])

    def test_fast_poll_stays_off_when_scan_is_already_five_seconds(self):
        c=coordinator()
        c._fast_poll_task=None
        c.update_interval=timedelta(seconds=5)
        c.hass=None
        c.config_entry=None
        c.start_valve_fast_poll()
        self.assertIsNone(c._fast_poll_task)
