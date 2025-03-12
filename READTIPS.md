# Development Tips

## Trunk-Based Development & Test-Driven Development

Lots of people have lots of opinions on these, but let me tell you I've thought about this
whole thing a million and a half times and I keep coming back to two central points:

1. People working together on something need to work on that _same thing_.

2. To make good progress, you need to set goals.

People think trunk-based development means you are constantly tripping over the other people, but in reality, you feel much more connected and have a much easier time, especially on smaller teams. The trick is to simply keep your work separate from other peoples and make small changes.

And test-driven development also gets such a strange wrap. The purpose is not just to have awesome automated tests, that's almost a side-effect. The purpose is to get the developer in a goal-based mindset.

Here are some tips to really make a project fly.

### Avoid Branches Like the Plague

I know it sounds ridiculous, and a LOT of developers will tell you to they are necessary, but until you have multiple teams or have open sourced it and need to take PRs from random strangers, there is actually very little use.

All a branch will do is give you space to become disconnected to the work of others and let you do bad habits like not committing often, not keeping things modular, and letting tests fail.

Just commit to main. And do it often. And if you find yourself reaching for that branch, ask yourself how you could instead make things more modular or fix that failing test before things get out of control.

### Make Small Changes

The bigger the change, the less likely it is you're going to get it done right, the less likely it is you're going to keep it focused. Breaking tasks down is hard and it takes experience, but try very hard to break off pieces of a big project. Think of it as a tree, and you need to take apples down one by one, start with the ones at the bottom, because trust me, by the time you get to the top, you'll be dealing with oranges... or bananas... or some other thing that's not even fruit like helicopter parts.

### Stay Modular

If your function is longer than a page long, it's probably too big. If it has more than one try...except block, it's probably too big.

By keeping things simple, so that the function does one thing and one thing only, you not only make it easy to reason about, but you make things easier to test, and you make things easier to build with others.

Are working on changes to something and you're in the middle of things, but you need to sync changes? That's easy, take your function and literally make a work in progress version by sticking "\_wip" at the end of it. Now as you're playing with it, you can swap it in and out of where it gets called with the previous version.

You can also do this with classes, this is how OOP was originally designed. You swap out the classes you need. For example `TicketsComClient` needs an upgrade to a function, make a new class that inherits from it, override that function, and now you have a class with new functionality that doesn't effect existing stuff, won't mess up your tests, won't mess up production.

### Use Feature Flags

You can use [launchdarkly](https://launchdarkly.com/), but you can also just use environment variables. The idea here is, if you are changing how a big piece of code works,

Back to that example of working in progress, even better than "function_wip", name it something useful, like "get_ticketscom_events_with_zyte()". Now at the top of "get_ticketscom_events()" add a feature flag check:

```python
def get_ticketscom_events(agency, org_id):
    if os.getenv('FF_ZYTE_FOR_EVENTS_QUERY'):
        return get_ticketscom_events_with_zyte(agency, org_id)
    ...
```

Then when you're working on it, you can set it in .env:

```env
...
FF_ZYTE_FOR_EVENTS_QUERY = 1
```

But when you push, I won't have that in my environment. In fact none of the code you are writing, because it's stuck in `get_ticketscom_events_with_zyte()` will ever bother me.

Even better, when you get it working, you can deploy to production or another environment with your feature flag turned on. Oh no, it's broken?? Simply turn it off.

After a while, that feature flag is obviously correct, so remove it and change `get_ticketscom_events_with_zyte()` to the canonical `get_ticketscom_events()`

### Test Things First

Testing isn't just for debugging. It's amazing for feature development. But developers often don't like it because a lot of times you are exploring the solution and don't even know what the final answer should be. The trick is simply to make a test for what you know in that moment.

So if I'm thinking, I want something to scrape the ticket seats in a new way, but not sure what, make a pytest that simply tests what you know now:

```python
def test_scrape_new_way_somehow():
  client = TicketsComClient()
  response = client.get_some_thing_not_sure()
  response.raise_for_status()
```

Well, `get_some_thing_not_sure()` doesn't even exist yet. But that's great! Now we know what to do next. Hack on that for a while, ah it should be getting the seat comfort score, so we should change it to:

```python
def test_seat_comfort(seats_fixture):
  client = TicketsComClient()
  response = client.get_seat_comfort(seats_fixture[0]['id'])
  response.raise_for_status()
```

Notice I added a `seats_fixture`, because you can't even THINK about seats unless you know what they mean. So make a fixture that lets you do that.

Now we got the data back, what to DO with it, now we can add more functionality...

### Watch Out for Errors!

One of the biggest mistakes novices and even senior developers make is catching exceptions without purpose. It's tempting to catch errors for debugging or to make things reliable, but follow this rule:

_Only catch errors when you know exactly what to do with them!_

By catching errors and logging or retrying or anything, you're accepting responsibility for it. You're saying "I need to log this because I can't see the data any other way" or "I have the tools in place to now retry this properly."

This is why most python linters will tell complain and tell you to only catch specific errors, and not a general "Exception". There are very very few situations where you wan to actually catch a general exception, because you probably don't know what to do with it!

Otherwise, it's okay to let errors go up the stack. In airflow, it means the task will fail (that's ok!). In pytest it means you'll see the error in the stack trace, great! But if you capture it and don't handle it well, now who knows where it went.
