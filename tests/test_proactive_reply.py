from datetime import datetime, timezone
from unittest import mock, IsolatedAsyncioTestCase
from unittest.mock import Mock, AsyncMock

from cheems.markov_cog import MarkovCog, reply_back
from cheems.proactive_markov_cog import ProactiveMarkovCog

# test data: Discord objects
from tests import override_test_config

d_bot = Mock()
d_user1 = Mock()
d_bot_user = Mock()
d_channel = Mock()
d_server = Mock()


def _make_msg(author: any = d_user1, channel: any = d_channel):
    time = datetime.now(tz=timezone.utc)
    return Mock(
        guild=d_server, author=author, channel=channel,
        system_content='Chinko!', created_at=time, attachments=[]
    )


class TestProactiveReply(IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        d_bot_user.configure_mock(id=100, bot=True)
        d_user1.configure_mock(id=123, name='Kagamin', discriminator=1111, bot=False)
        d_channel.configure_mock(id=200, name='Lucky channel', guild=d_server)
        d_server.configure_mock(id=789, name='My server', me=d_bot_user)

    @mock.patch('cheems.markov_cog.reply_back')
    async def test_bot_reply_limit(self, reply: AsyncMock):
        cog = MarkovCog(Mock(user=d_bot_user, commands=[]))
        other_bot = Mock(id=101, bot=True, discriminator=1112)
        msg = _make_msg(other_bot)
        msg.is_system.return_value = False
        msg.reference.resolved.author = d_bot_user
        msg.mentions = []

        for _ in range(5):
            await cog.on_message(msg)
            await cog.on_message(_make_msg(d_bot_user))
        self.assertEqual(reply.await_count, 3)

        msg.channel = Mock(id=201)
        await cog.on_message(msg)
        self.assertEqual(reply.await_count, 4)
        msg.channel = d_channel
        msg.author = d_user1
        await cog.on_message(msg)
        msg.author = other_bot
        await cog.on_message(msg)
        self.assertEqual(reply.await_count, 6)

    @mock.patch('cheems.markov_cog._continue_prompt', return_value='hello')
    async def test_bot_mention_limit(self, prompt):
        cog = MarkovCog(Mock(user=d_bot_user, commands=[]))
        msg = _make_msg(Mock(id=101, bot=True, discriminator=1112))
        msg.is_system.return_value = False
        msg.reference = None
        msg.mentions = [d_bot_user]
        msg.channel = Mock(id=201, send=AsyncMock(), guild=d_server)
        for _ in range(5):
            await cog.on_message(msg)
        self.assertEqual(msg.channel.send.await_count, 3)

    @mock.patch('cheems.proactive_markov_cog.reply_back')
    async def test_reply_after_period(self, reply_mock_fn: AsyncMock) -> None:
        override_test_config('''
proactive_reply:
  period_msgs: 3
  servers:
    My server:
      channels:
        allowlist:
          - Lucky channel
        ''')
        cog = ProactiveMarkovCog(Mock(user=d_bot))

        await cog.on_message(_make_msg())
        reply_mock_fn.assert_not_called()

        await cog.on_message(_make_msg())
        reply_mock_fn.assert_not_called()

        msg = _make_msg()
        await cog.on_message(msg)
        reply_mock_fn.assert_called_with(msg, use_channel=True)

        reply_mock_fn.reset_mock()
        await cog.on_message(_make_msg())
        reply_mock_fn.assert_not_called()

    @mock.patch('cheems.proactive_markov_cog.reply_back')
    async def test_reply_no_period(self, reply_mock_fn: AsyncMock) -> None:
        override_test_config('''
proactive_reply:
  period_msgs: 0
  servers:
    My server:
      channels:
        allowlist:
          - Lucky channel
        ''')
        cog = ProactiveMarkovCog(Mock(user=d_bot))

        await cog.on_message(_make_msg(Mock(id=101, bot=True, discriminator=1112)))
        reply_mock_fn.assert_not_called()

        msg = _make_msg()
        await cog.on_message(msg)
        await reply_back(msg)
        reply_mock_fn.assert_called_with(msg, use_channel=True)

        reply_mock_fn.reset_mock()
        await cog.on_message(msg)
        await reply_back(msg)
        reply_mock_fn.assert_called_with(msg, use_channel=True)

    @mock.patch('cheems.proactive_markov_cog.reply_back')
    async def test_reply_blocked_server(self, reply_mock_fn: AsyncMock) -> None:
        override_test_config('''
proactive_reply:
  period_msgs: 0
  servers:
    Other server:
        ''')
        cog = ProactiveMarkovCog(Mock(user=d_bot))

        await cog.on_message(_make_msg())
        reply_mock_fn.assert_not_called()

    @mock.patch('cheems.proactive_markov_cog.reply_back')
    async def test_reply_blocked_channel(self, reply_mock_fn: AsyncMock) -> None:
        override_test_config('''
proactive_reply:
  period_msgs: 0
  servers:
    My server:
      channels:
        allowlist:
          -
        ''')
        cog = ProactiveMarkovCog(Mock(user=d_bot))

        await cog.on_message(_make_msg())
        reply_mock_fn.assert_not_called()
