import os
import unittest
import tempfile
from unittest.mock import patch

with patch.dict(os.environ, BOT_TOKEN="test", CHAT_ID="test"):
    import bot


def game(gid=782489128, state="playing", banker=(5,13)):
    def cards(ranks):
        return [{"R":r,"S":s} for s,r in enumerate(ranks,1)]
    return dict(id=gid,scores=dict(statistic=dict(main=dict(
        S=state,P=cards((8,9)),B=cards(banker)))))


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for key,val in dict(records={},processed_games=set(),game_numbers={},
                DELIVERY_FILE=tmp.name+"/state.json",GAME_NUMBERS_FILE=tmp.name+"/n.json").items():
            ctx=patch.object(bot,key,val)
            ctx.start()
            self.addCleanup(ctx.stop)
        for name, result in [('send_message',111),('edit_message',True)]:
            ctx=patch.object(bot,name,return_value=result)
            setattr(self,name,ctx.start())
            self.addCleanup(ctx.stop)

    def test_retry_after_restart(self):
        bot.tick([game()],1)
        self.edit_message.side_effect=[False,True]
        bot.tick([game(state="win1",banker=(5,13,1))],2)
        self.assertFalse(bot.processed_games)
        bot.records.clear()
        bot.load_delivery()
        bot.tick([],5)
        bot.tick([],10)
        self.assertEqual(self.edit_message.call_count,2)
        self.assertIn("✅7",self.edit_message.call_args.args[1])
        self.assertEqual(self.edit_message.call_args.args[0],111)
        self.assertIn("782489128",bot.processed_games)

    def test_missing_banker_card(self):
        bot.tick([game()],1)
        for n in (2,3,4):
            bot.tick([game(2)],n)
        self.edit_message.assert_not_called()
        bot.tick([game(state="draw",banker=(5,13,2))],5)
        self.assertIn("🔰",self.edit_message.call_args.args[1])

    def test_complete_after_disappearance(self):
        bot.tick([game(banker=(6,13))],1)
        bot.tick([],2)
        bot.tick([game(2)],3)
        self.edit_message.assert_not_called()
        bot.tick([game(2)],4)
        self.assertIn("#поКартам",self.edit_message.call_args.args[1])

    def test_first_send_failure(self):
        self.send_message.side_effect=[None,112]
        bot.tick([game(state="win2",banker=(8,13))],1)
        bot.tick([],4)
        self.assertEqual(self.send_message.call_count,2)
        self.assertIn("782489128",bot.processed_games)
