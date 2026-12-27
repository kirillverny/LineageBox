"""Sentences the catalog keeps, or the code puts together, in English, said in the viewer's language where a page shows
them: Recent changes, the activity list, a service's problem, why a match was made. They are written once, by the
worker or whoever made the change, and read by people who each have a language of their own (i18n.py); so what is kept
stays English, and say() (the templates' `kept` filter) finds which of the sentences below it is, and fills in the
names and numbers it has in the translation of that one.

A sentence that isn't below is shown as it is kept. tests/test_kept_sentences.py looks through the code for
those missing. The names of the places in them say what goes there, and so what else is said in the viewer's language:
see _PARTS."""
import functools
import re

from lineagebox import dates, events, i18n, kin_words
from lineagebox.i18n import N_, gettext, ngettext

# What Recent changes keeps (changes.tracking)
CHANGES = (
    N_("Added %(name)s"),
    N_("Changed %(name)s's details"),
    N_("Gave %(name)s another name, %(other)s"),
    N_("Took off another name"),
    N_("Merged %(a)s into %(b)s"),
    N_("Removed %(name)s"),
    N_("Saved a life event of %(name)s"),
    N_("Deleted a life event"),
    N_("Moved a life event to %(name)s"),
    N_("Linked %(name)s as %(whose)s's %(label)s"),
    N_("Added %(name)s as %(whose)s's %(label)s"),
    N_("Took off a family link (%(what)s)"),
    N_("Said how a child belongs to a parent (%(what)s)"),
    N_("sibling"),
    N_("partner"),
    N_("birth"),
    N_("adopted"),
    N_("foster"),
    N_("Made a document of %(n)s pages (%(kind)s)"),
    N_("Said what a document is"),
    N_("Said what a document is (%(kind)s)"),
    N_("Gave page %(n)s of a document its words"),
    N_("Put %(n)s pages with a document"),
    N_("Put %(n)s page with a document"),
    N_("Said who %(n)s people in a document are"),
    N_("Said who is named in a document"),
    N_("Said what a document is a record of"),
    N_("Took off what a document is a record of"),
    N_("Marked a photo as a document (%(kind)s)"),
    N_("Said a photo is not a document"),
    N_("Corrected the words of page %(n)s of a document"),
    N_("Took page %(n)s out of a document"),
    N_("Moved page %(n)s of a document"),
    N_("Attached a scan of a photo's back"),
    N_("Took the scan of a photo's back away"),
    N_("Put right %(name)s's clock"),
    N_("Put back %(name)s's dates"),
    N_("Wrote a comment on a photo"),
    N_("Changed a comment on a photo"),
    N_("Took a comment off a photo"),
    N_("Wrote a photo's caption"),
    N_("Took a photo's caption off"),
    N_("Put %(name)s in %(group)s"),
    N_("Put %(name)s and %(n)s of their family in %(group)s"),
    N_("Took someone out of %(group)s"),
    N_("Changed someone's sex"),
    N_("Changed %(name)s's birth date"),
    N_("Split %(name)s's name"),
    N_("Said names are split right"),
    N_("Wrote %(name)s's life story"),
    N_("Wrote %(name)s's notes"),
    N_("Chose %(name)s's portrait"),
    N_("Cited a source for %(name)s"),
    N_("Changed the source %(name)s"),
    N_("Took a source off"),
    N_("Said a face was named right whatever its age says"),
    N_("Said %(photos)s had no faces to find"),
    N_("Named %(faces)s %(name)s"),
    N_("Hid a group of %(faces)s"),
    N_("Took a name off a face"),
    N_("Marked something as not a face"),
    N_("Set a face aside"),
    N_("Said they don't know %(faces)s"),
    N_("Asked the family who a face is"),
    N_("Stopped asking the family who a face is"),
    N_("Ignored %(faces)s in a photo"),
    N_("Ignored %(faces)s in a video"),
    N_("Renamed %(name)s to %(other)s"),
    N_("Confirmed %(faces)s as %(name)s"),
    N_("Said a face isn't %(name)s"),
    N_("Said %(faces)s aren't %(name)s"),
    N_("Said yes to %(faces)s at least %(m)s%% sure"),
    N_("Took off %(b)s as %(a)s's parent"),
    N_("Took off %(a)s and %(b)s as brother or sister"),
    N_("Took off %(a)s and %(b)s as a couple"),
    N_("Took off %(name)s as %(whose)s's %(label)s"),
    N_("Said %(a)s and %(b)s are partners"),
    N_("Said %(a)s and %(b)s are former partners"),
    N_("Said %(a)s was born to %(b)s"),
    N_("Said %(a)s was adopted by %(b)s"),
    N_("Said %(a)s was fostered by %(b)s"),
    N_("Said what the folder %(name)s means"),
    N_("Had the folder %(name)s read again"),
    N_("Dated a photo by the back of its print: %(date)s"),
    N_("Set aside the date read on the back of a print"),
    N_("Tagged a photo “%(tag)s”"),
    N_("Tagged %(photos)s “%(tag)s”"),
    N_("Took the tag “%(tag)s” off a photo"),
    N_("Took the tag “%(tag)s” off %(photos)s"),
    N_("Took the tag “%(tag)s” off every photo"),
    N_("Renamed the tag “%(tag)s” to “%(other)s”"),
    N_("Put the tag “%(tag)s” into “%(other)s”"),
    N_("Added %(name)s to a photo"),
    N_("Added %(name)s to %(photos)s"),
    N_("Took someone off a photo"),
    N_("Dated %(photos)s %(date)s"),
    N_("Dated a photo %(date)s"),
    N_("Dated a photo automatically"),
    N_("Said %(photos)s were the right way up as they are"),
    N_("Took a photo's place off the map"),
    N_("Put a photo on the map"),
    N_("Took a folder's place off the map"),
    N_("Put a folder on the map"),
    N_("Took %(photos)s off the map"),
    N_("Put %(photos)s on the map"),
    N_("Said %(photos)s of papers were fine to show"),
    N_("Hid %(photos)s of private papers from family members"),
    N_("Hid a photo from family members"),
    N_("Showed a photo to family members again"),
    N_("Hid the folder %(name)s from family members"),
    N_("Showed the folder %(name)s to family members again"),
    N_("Suggested removing %(photos)s"),
    N_("Shared %(what)s with %(whom)s"),
    N_("Shared %(what)s with everyone with an account"),
    N_("Stopped sharing %(what)s"),
    N_("your uploads folder"),
    N_("the folder “%(name)s”"),
    N_("the album “%(name)s”"),
    N_("the tour “%(name)s”"),
    N_("a photo"),
    N_("a folder"),
    N_("a tour"),
    N_("an album"),
    N_("a life event"),
    N_("a person"),
    N_("Recorded a story about %(what)s"),
    N_("Corrected a recorded story's words"),
    N_("Took a recorded story away"),
    N_("Put a transcript's line back as heard"),
    N_("Corrected a line of a transcript"),
    N_("Said a scan's date was right as it is"),
    N_("Wrote %(name)s's name in other languages"),
    N_("Wrote %(name)s's life story in other languages"),
    N_("Wrote a photo's caption in other languages"),
    N_("Wrote the tag “%(tag)s” in other languages"),
    N_("Wrote the album “%(name)s” in other languages"),
    N_("Wrote the place “%(name)s” in other languages"),
    N_("Wrote “%(name)s” in other languages"),
    N_("Showed %(name)s to %(whom)s"),
    N_("Hid %(name)s from %(whom)s"),
    N_("Took the exception for %(name)s off %(whom)s"),
    N_("Added photos to the album “%(name)s”"),
    N_("Put the album “%(name)s” in date order"),
    N_("Took %(photos)s out of the album “%(name)s”"),
    N_("Deleted the album “%(name)s”"),
    N_("Took the start of the journey of “%(name)s” off the map"),
    N_("Took the end of the journey of “%(name)s” off the map"),
    N_("Put where the journey of “%(name)s” started on the map"),
    N_("Put where the journey of “%(name)s” ended on the map"),
    N_("Put where the journey of “%(name)s” started and ended on the map"),
    N_("Brought in %(name)s (%(photos)s)"),
    N_("Took a caption off in the album “%(name)s”"),
    N_("Wrote a caption in the album “%(name)s” in other languages"),
    N_("Showed %(name)s and their family to %(whom)s"),
    N_("Hid %(name)s and their family from %(whom)s"),
)

# The activity list on the Status page (activity.log), a line and what may follow it
ACTIVITY = (
    N_("%(service)s: %(why)s"),
    N_("%(service)s works again"),
    N_("%(name)s (a connected app) was disconnected: it sent a refresh token it had used before, so someone may "
       "have copied it. If the app is yours, connect it again."),
    N_("backup: %(name)s (%(size)s) made and checked in %(secs)s s; %(n)s kept in %(folder)s"),
    N_(", %(n)s older deleted"),
    N_("backup: %(name)s could not all be copied beside it (%(why)s)"),
    N_("720p copies: started"),
    N_("720p copies: made %(n)s in %(m)s min; %(left)s still to make"),
    N_("720p copies failed: %(why)s"),
    N_("sidecars: wrote %(n)s, took away %(m)s"),
    N_("backs of prints: wrote the date into %(photos)s"),
    N_("backs of prints: looked at %(n)s backs for writing"),
    N_("backs of prints: looked at %(n)s back for writing"),
    N_("backs of prints: the AI read %(n)s backs"),
    N_("backs of prints: the AI read %(n)s back"),
    N_("reorganize folders: moved %(n)s files"),
    N_("reorganize folders: put back %(n)s files"),
    N_("reorganize folders: stopped after %(n)s files"),
    N_("; deleted %(n)s junk files"),
    N_("; took away %(n)s empty folders"),
    N_("; %(n)s could not be moved"),
    N_("uploads: deleted %(n)s left half sent when LineageBox was stopped"),
    N_("A photo frame link was made: %(name)s"),
    N_("A photo frame link was turned off: %(name)s"),
    N_("%(who)s signed in with a passkey"),
    N_("%(who)s made a passkey with a link"),
    N_("%(who)s added a passkey"),
    N_("A passkey of %(who)s was taken away (%(name)s)"),
    N_("A link for making a passkey was made for %(who)s"),
    N_("A sign-in with a passkey was turned away: %(why)s"),
    N_("%(who)s signed in"),
    N_("%(who)s signed in with a code, at home"),
    N_("Sign-in turned away: %(who)s has no account"),
    N_("Sign-in codes for %(who)s were tried too often: stopped for 15 minutes"),
    N_("A sign-in with a code was turned away (%(who)s)"),
    N_("A sign-in with Google through ourplace.here was turned away: %(why)s"),
    N_("Sign-in codes for %(who)s were wrong %(n)s times today: they are stopped until tomorrow"),
    N_("Google refused a sign-in: %(why)s"),
    N_("no reason given"),
    N_("An upload by %(who)s could not be written: %(why)s"),
    N_("worker started: watching %(folder)s; Ollama %(url)s; looking for new photos every %(m)s min"),
    N_("worker started: watching no folders yet (pick one on the Settings page); Ollama %(url)s; looking for new "
       "photos every %(m)s min"),
    N_("people: recognized %(n)s faces, %(m)s unnamed groups"),
    N_("people: named %(n)s faces in videos after the same person on other frames"),
    N_("slideshow videos: made %(n)s"),
    N_("search: indexed %(photos)s"),
    N_("search: indexed %(n)s new photos"),
    N_("search by meaning: read %(n)s descriptions"),
    N_("ingest: previews made again for %(photos)s back in the photo folders"),
    N_("ingest: %(n)s folders renamed or moved on the share keep what was set for them"),
    N_("ingest: %(n)s new images, %(m)s duplicates, %(failed)s undecodable, %(of)s at a time"),
    N_("; %(n)s saved again by another program, their names and dates kept"),
    N_("ingest: %(n)s files hold another picture than before, without the names, dates and albums of the old one; "
       "put that back in the photo folders, and it has them again: %(files)s"),
    N_("previews: made %(n)s again in their photos' own colors"),
    N_("previews: %(n)s photos and videos had theirs gone; making them again from the originals"),
    N_("previews: deleted those of %(photos)s whose files are gone"),
    N_("other apps: read %(photos)s, %(m)s had names, tags or dates; named %(of)s faces and people in photos"),
    N_("; %(left)s left to read"),
    N_(", %(failed)s couldn't be written (tried again later)"),
    N_("; %(left)s photos left"),
    N_("; %(left)s photos to go"),
    N_("; every photo looked at closely"),
    N_("places: found %(n)s more place names on the map"),
    N_("sharpness: measured %(photos)s"),
    N_("check files: read %(n)s files whole"),
    N_("; %(n)s damaged (Cleanup → Damaged files)"),
    N_(", none damaged"),
    N_("news: %(n)s new on New for you"),
    N_(", %(failed)s failed"),
    N_(", %(left)s left"),
    N_("scan: %(n)s new, %(m)s changed, %(of)s newly missing, %(failed)s errors"),
    N_("scan: %(n)s new, %(m)s changed, %(of)s newly missing, %(failed)s errors (%(said)s)"),
    N_("scan: left out %(n)s files or folders whose names have characters that can't be read; rename them: %(files)s"),
    N_("changes: forgot %(n)s made over %(m)s days ago"),
    N_("stories: deleted %(n)s recordings taken away or no longer used"),
    N_("Removed folders: %(n)s files that were deleted there by hand are forgotten"),
    N_("chapters: %(n)s chapters and %(m)s more frames in %(of)s long videos in %(took)s min"),
    N_("Ollama at %(url)s is not answering; descriptions wait for a later pass"),
    N_("faces: %(n)s faces in %(photos)s (%(secs)s s/photo)"),
    N_("; %(n)s previews couldn't be opened and are made again"),
    N_("faces: looked again at %(photos)s, found %(n)s more faces, recognized %(m)s"),
    N_("faces: looked closely at %(photos)s, found %(n)s more faces, recognized %(m)s"),
    N_("transcribe: %(n)s videos and recordings, %(m)s stories (%(of)s min of sound) in %(took)s min, %(failed)s "
       "failed, %(left)s left"),
    N_(" (Whisper stopped answering)"),
    N_(" (Ollama stopped answering)"),
    N_(" (stopped: %(why)s)"),
    N_("the describing hours are over"),
    N_("time to look for new photos"),
    N_("Check now was pressed"),
    N_("someone asked for a slideshow video"),
    N_("the settings changed"),
    N_("pass started: %(why)s"),
    N_("scheduled"),
    N_("Check now"),
    N_("a slideshow video was asked for"),
    N_("settings changed"),
    N_("describing hours started"),
    N_("Ollama is answering again"),
    N_("Ollama's model is ready"),
    N_("turned photos: the AI looked at %(n)s that their faces say are turned"),
    N_("document dates: the AI read the dates on %(n)s scanned documents"),
    N_("document dates: the AI read the dates on %(n)s scanned document"),
    N_("count people: the AI counted the people in %(photos)s"),
    N_("read papers: %(n)s pages read, %(photos)s looked at for papers"),
    N_("read papers: %(n)s page read, %(photos)s looked at for papers"),
    N_("sum up papers: %(n)s documents read for what they are"),
    N_("sum up papers: %(n)s document read for what they are"),
    N_("describe again: %(photos)s as asked, %(failed)s failed"),
    N_("; %(n)s asked of a model that can't (%(why)s)"),
    N_("folders: read %(n)s new folder names"),
    N_("worker: %(why)s; trying again in 5 min"),
    N_("describe: %(photos)s in %(m)s min"),
    N_(" (%(secs)s s each)"),
    N_("%(stage)s failed: %(why)s"),
)

# What keeps a service from working (settings.set_problem), what services answer, and what the worker is at
PROBLEMS = (
    N_("Free address"),
    N_("Sidecars"),
    N_("Search by meaning"),
    N_("Reading documents"),
    N_("Reading the photo folders"),
    N_("%(said)s. Without a new one browsers warn about the address, and passkeys and the phone app stop working. "
       "LineageBox tries again every few hours. The last try: %(why)s"),
    N_("%(said)s: %(why)s LineageBox tries again every few hours."),
    N_("The certificate of %(host)s runs out on %(date)s and couldn't be renewed"),
    N_("The certificate of %(host)s ran out on %(date)s and couldn't be renewed"),
    N_("Another LineageBox uses this one's free address, %(host)s, from another house (%(address)s): a copy of "
       "this one's data, such as a backup put back on another machine. Each takes the address from the other, so "
       "it leads here only some of the time. Stop whichever is the copy."),
    N_("%(host)s is yours, but it has no certificate yet: %(why)s LineageBox tries again by itself within ten "
       "minutes, or press Get the certificate."),
    N_("The free address %(host)s: %(why)s"),
    N_("%(why)s. Place names wait to be put on the map."),
    N_("%(why)s (for “%(name)s”)"),
    N_("OpenStreetMap could not be reached (%(error)s)"),
    N_("The photo folders are read-only here, or LineageBox may not write in them, so the XMP sidecars wait: let "
       "LineageBox write in them, or turn sidecars off (Settings → Other photo programs)."),
    N_("ffmpeg wasn't found, so videos are not read, copied or transcribed until it is installed (docs/install.md)."),
    N_("Ollama has no model named %(model)s: download it with the button in Settings → AI. Until then search "
       "finds words only."),
    N_("Transcribing failed: %(why)s"),
    N_("Describing failed: %(why)s"),
    N_("Ollama answered %(status)s: %(why)s"),
    N_("Whisper answered %(status)s: %(why)s"),
    N_("Ollama has no model named %(model)s. Download it with the button on the Settings page, or pick another model."),
    N_("Ollama could not say what %(model)s is: %(why)s"),
    N_("What answers at %(url)s doesn't answer like Ollama: is the address right?"),
    N_("%(model)s can't look at pictures (it can do: %(can)s). Pick a model with vision, such as %(models)s."),
    N_("Not answering (%(error)s). Is the machine on and Ollama running?"),
    N_("Not answering (%(error)s). Is the machine on and the Whisper service running?"),
    N_("Ollama %(version)s answers, but has no models yet. Download %(model)s with the button below."),
    N_("Ollama %(version)s answers, but has no model named %(model)s. It has: %(models)s. Download it with the "
       "button below, or pick one of those."),
    N_("Ollama %(version)s answers and has %(model)s, but: %(why)s"),
    N_("Ollama %(version)s answers and has %(model)s, which can look at pictures."),
    N_(" It has no %(model)s for search by meaning yet: download it with the button below, and until then search "
       "finds words only."),
    N_(" It has no %(model)s for reading documents yet: download it with the button below, and until then papers "
       "and the backs of prints aren't read."),
    N_(" Papers and the backs of prints aren't read, though: %(why)s"),
    N_("No speech-to-text service is set, so videos, recordings and stories get no transcripts."),
    N_("Whisper answers, and is downloading %(file)s first (see the Status page)."),
    N_("Whisper answers, but: %(why)s"),
    N_("Whisper answers: %(model)s on the %(device)s (%(engine)s)."),
    N_(" The same goes for %(n)s more folders."),
    N_("LineageBox runs as user %(who)s, which may not read %(folders)s. Run it as the user the photos belong to "
       "(PUID and PGID), or let its user read them."),
    N_("LineageBox may not read %(folders)s. Run it as the user the photos belong to, or let its user read them."),
    N_("%(folder)s can't be read (%(error)s)."),
    N_("%(folder)s isn't there. Was it moved or renamed, or is its disk or share not connected? If it is gone for "
       "good, stop watching it in Settings → Watched folders."),
    N_("%(folder)s: only %(n)s of the %(photos)s and videos it had. Is its disk or share connected? Nothing in it "
       "is marked missing until it is back. If you emptied it yourself, say so in Settings → Watched folders."),
    N_("%(folder)s: no photos or videos found, but %(n)s were there before. Is its disk or share connected? "
       "Nothing in it is marked missing until it is back. If you emptied it yourself, say so in Settings → "
       "Watched folders."),
    N_("The site is on plain HTTP, because its certificate could not be used. %(why)s"),
    N_("The copy of the catalog made at %(time)s failed: %(why)s"),
    N_("No copy of the catalog has been made since %(time)s. The worker makes one a day: is it running?"),
    N_("LineageBox can't write in %(folder)s: give the user it runs as (PUID) that folder, or pick another one "
       "under Settings → Backup."),
    N_("The disk of %(folder)s is full: make room there, or pick another folder under Settings → Backup."),
    N_("The copy couldn't be written in %(folder)s: %(why)s."),
    N_("The copy couldn't be made: %(why)s."),
    N_("The catalog couldn't be opened to copy it: %(why)s."),
    N_("It hasn't answered since %(time)s, so photos wait to be described. Is the PC it runs on on?"),
    N_("%(repository)s has no releases on GitHub yet."),
    N_("GitHub answered %(status)s."),
    N_("The newest release's name (%(name)s) isn't a version number."),
    N_("GitHub could not be reached (%(error)s)."),
    N_("Docker could not be reached (%(error)s)"),
    N_("%(image)s could not be downloaded: %(why)s"),
    N_("The updater can't work: %(why)s"),
    N_("Downloading %(image)s…"),
    N_("Restarting %(name)s with the new version…"),
    N_("Waiting for Docker to answer…"),
    N_("LineageBox is up to date: there was no newer version to install."),
    N_("Updated %(names)s."),
    N_("The last update stopped half way, and went on later. %(why)s"),
    N_("The last update stopped half way, and not all of it could be put right. %(why)s"),
    N_("The last update stopped half way; what it had stopped was started again. Try again."),
    N_(" The rest still run the version before, which may not start again after a restart: press Update now again "
       "to finish."),
    N_(" While one of LineageBox's containers doesn't stay up, the updater tries again by itself every ten minutes."),
    N_(" The one before goes on."),
    N_(" The one before was put back."),
    N_(" The one before couldn't be put back yet (%(why)s): the updater tries again every minute."),
    N_(" Once what stopped the new version is cured, press Update now again."),
    N_("The new version of %(name)s stopped: %(why)s."),
    N_(" The one before was put back, but it stopped: %(why)s."),
    N_("The AI's answer ran too long."),
    N_("The AI's answer wasn't JSON."),
    N_("The AI's answer ran past its room twice: the page may be too dense, or it repeated itself."),
    N_("The AI couldn't read it: %(why)s"),
    N_("The AI couldn't count them: %(why)s"),
    N_("The AI's answer didn't make sense. Try again."),
    N_("The AI's answer didn't make sense."),
    N_("The AI isn't answering (%(error)s). Is the computer it runs on switched on?"),
    N_("Its picture can't be read just now: %(why)s"),
    N_("Its preview can't be read just now: %(why)s"),
    N_("Its preview isn't made yet: the worker makes it on its next pass."),
    N_("No such photo."),
    N_("video: %(why)s"),
    N_("paper: %(why)s"),
    N_("no picture or sound in it"),
    N_("its sound wave could not be drawn"),
    N_("no frame at %(secs)s s"),
    N_("no frame could be read"),
    N_("its length can't be read, or is over 12 hours: no copy is made"),
    N_("not a paper: too few words for a letter or a page of notes"),
    N_("song: tagged as a song from an album (its artist, album and track), so left out as music"),
    N_("it is cut short"),
    N_("photos and videos to describe"),
    N_("videos and recordings to transcribe"),
    N_("videos to make 720p copies of"),
    N_("folders to read the names of"),
    N_("files to check for damage"),
    N_("recorded stories to transcribe"),
    N_("long videos to find chapters in"),
    N_("descriptions to read for search by meaning"),
    N_("place names to find on the map"),
    N_("photos to write XMP sidecars beside"),
    N_("photos to read other apps' names from"),
    N_("files to read that couldn't be read whole the last time"),
    N_("Looking for new and changed files"),
    N_("Backing up the catalog"),
    N_("Reading new photos"),
    N_("Grouping similar shots"),
    N_("Reading folder names (AI)"),
    N_("Dating photos from folder names"),
    N_("Finding faces"),
    N_("Recognizing named people"),
    N_("Grouping faces"),
    N_("Measuring sharpness"),
    N_("Finding places on the map"),
    N_("Updating the search"),
    N_("Describing photos and videos (AI)"),
    N_("Saving tours and albums as videos"),
    N_("Transcribing videos, recordings and stories (Whisper)"),
    N_("Finding chapters in long videos"),
    N_("Tidying recorded stories"),
    N_("Tidying slideshow music"),
    N_("Asking Ollama about its models"),
    N_("Describing photos again, as asked (AI)"),
    N_("Reading descriptions for search by meaning (AI)"),
    N_("Looking for faces again, as asked"),
    N_("Looking closely at every photo for faces"),
    N_("Counting the people in photos whose faces don't add up (AI)"),
    N_("Working out how sure each recognized face is"),
    N_("Working out who the unnamed faces beside people named may be"),
    N_("has a port that isn't a number from 1 to 65535"),
    N_("isn't an address starting with http:// and a machine's name or address"),
    N_("should be only the machine and port, with nothing after them"),
    N_("OpenStreetMap refused the lookups (%(status)s), so none are made for a day"),
    N_("OpenStreetMap refused the lookups (%(status)s), so none are made for %(n)s minutes"),
    N_("OpenStreetMap answered %(status)s"),
    N_("The name is too long to ask OpenStreetMap for"),
    N_("OpenStreetMap's answer could not be read"),
)

# Cleanup: why files were removed or kept, suggested dates (date_hints.py), the family tree (family_check.py)
CLEANUP = (
    N_("similar shots: %(what)s"),
    N_("all groups"),
    N_("smaller copies"),
    N_("same-size copies"),
    N_("raw + jpeg"),
    N_("raw + jpeg (kept the RAW)"),
    N_("raw + jpeg (kept the JPEG)"),
    N_("copies without the camera date"),
    N_("burst shots"),
    N_("4 or more photos"),
    N_("extra copies in %(folder)s"),
    N_("copies in %(folder)s (kept in %(other)s)"),
    N_("removed on its photo page"),
    N_("a copy removed on its photo page"),
    N_("the back of a print, its date given to its front"),
    N_("the folder %(name)s removed"),
    N_("no faces found"),
    N_("suggested for removal"),
    N_("damaged"),
    N_("private papers"),
    N_("blank or blurry"),
    N_("folder: %(name)s"),
    N_("tour: %(name)s"),
    N_("search: %(name)s"),
    N_("person: %(name)s"),
    N_("album: %(name)s"),
    N_("year: %(name)s"),
    N_("tag: %(name)s"),
    N_("%(name)s: only %(other)s is entered"),
    N_("%(name)s: only %(other)s is entered as an adoptive parent"),
    N_("%(name)s: %(people)s are all entered"),
    N_("%(people)s, parents of %(children)s"),
    N_("%(name)s, parent of %(children)s"),
    N_("%(name)s: died %(died)s, before being born %(born)s"),
    N_("%(name)s: born %(born)s, when %(parent)s (born %(date)s) was not yet born"),
    N_("%(name)s: born %(born)s, when %(parent)s (born %(date)s) was at most %(n)s"),
    N_("%(name)s: born %(born)s, when %(parent)s (born %(date)s) was %(n)s"),
    N_("%(name)s: born %(born)s, when %(parent)s was at least %(n)s"),
    N_("%(name)s: born %(born)s, when %(parent)s was %(n)s"),
    N_("%(name)s: born %(born)s, after %(parent)s died %(died)s"),
    N_("%(name)s: %(event)s %(date)s, after dying %(died)s"),
    N_("%(name)s: %(event)s %(date)s, at %(n)s at most"),
    N_("%(name)s: %(event)s %(date)s, at %(n)s"),
    N_("in %(year)s"),
    N_("lived in %(place)s"),
    N_("had a home"),
    N_("an event"),
    N_("worked"),
    N_("had a nationality"),
    N_("had a religion"),
    N_("had a title"),
    N_("in military service"),
    N_("%(name)s: in %(photos)s from %(years)s, before being born %(born)s"),
    N_("%(name)s: in %(photos)s from %(years)s, years after dying %(died)s"),
    N_("%(name)s: in a photo from %(year)s, before %(parent)s (a parent) was born %(born)s"),
    N_("Probably %(date)s"),
    N_("Not before %(year)s"),
    N_("It looks like winter to the AI."),
    N_("It looks like spring to the AI."),
    N_("It looks like summer to the AI."),
    N_("It looks like fall to the AI."),
    N_("The photos just before and after it in its folder were taken in %(date)s."),
    N_("%(photos)s beside it in its folder were taken in %(date)s."),
    N_("Most of the %(photos)s beside it in its folder were taken in %(date)s."),
    N_("%(year)s and %(other)s"),
    N_("%(name)s, in it, was born %(born)s."),
    N_("%(name)s looks like a young child in it."),
    N_("%(name)s, in it, died in %(year)s."),
    N_("%(file)s: %(why)s"),
    N_("it was moved or changed just now"),
    N_("something else is already at that path"),
    N_("kept, as the other pages of its document would be lost from view: take them out of the document first"),
    N_("kept, as it is new or was changed, and hasn't been read again yet"),
    N_("kept, as its other copy is damaged or no longer there"),
    N_("kept, it is the only copy"),
    N_("kept, as the photo that would stay instead is damaged or no longer there"),
    N_("its disk or share isn't connected just now, so what was removed from it is still there"),
    N_("kept, as the photo that was to stay in the library is damaged or no longer there: restore this one"),
    N_("%(format)s files can't be turned here, only JPEG, TIFF, NEF and PNG"),
    N_("%(format)s files can't be changed here, only JPEG, TIFF and NEF"),
    N_("LineageBox needs ExifTool to change photo files, and it isn't installed here"),
    N_("only one face says so"),
    N_("the AI thinks it is the right way up"),
    N_("smaller copy (%(share)s of the pixels)"),
    N_("same picture, same size"),
    N_("the JPEG"),
    N_("the RAW file"),
    N_("no camera date"),
    N_("is cut short"),
    N_("is cut short, before its picture"),
    N_("isn't a JPEG any more"),
    N_("has a blank stretch of %(size)s KB in its picture, as a failing disk leaves"),
    N_("doesn't decode (%(error)s)"),
    N_("can't be read (%(error)s)"),
    N_("changed, and can't be read whole since: %(why)s"),
    N_("its bytes changed since it was cataloged, though its size and date didn't"),
    N_("on its photo page"),
    N_("on Suggested dates"),
    N_("removed on Suggested dates"),
    N_("papers and documents"),
    N_("screens and screenshots"),
    N_("wiring, parts and repairs"),
    N_("a document of the kind %(what)s"),
    N_("passport or id"),
    N_("money or tax paper"),
    N_("a number set out like a Social Security number"),
    N_("a number set out like a bank card's"),
    N_("the words Social Security"),
    N_("a driver's license's words"),
    N_("a date of birth"),
)

# What Cleanup looks for in the AI's descriptions (private.PHRASES, cleanup.REFERENCE), shown on the photo that has it
WORDS = (
    N_("driver's license"), N_("drivers license"), N_("driver license"), N_("driver's licence"),
    N_("driving licence"), N_("id card"), N_("identification card"), N_("identity card"), N_("photo id"),
    N_("state id"), N_("passport"), N_("social security card"), N_("social security number"), N_("green card"),
    N_("permanent resident card"), N_("military id"), N_("student id"), N_("credit card"), N_("debit card"),
    N_("bank card"), N_("bank statement"), N_("checkbook"), N_("check book"), N_("personal check"), N_("bank check"),
    N_("cheque"), N_("pay stub"), N_("paystub"), N_("payslip"), N_("pay slip"), N_("tax return"), N_("tax form"),
    N_("tax forms"), N_("w-2"), N_("w2 form"), N_("1099"), N_("form 1040"), N_("account number"),
    N_("routing number"), N_("password"), N_("pin number"), N_("insurance card"), N_("health insurance"),
    N_("medicare card"), N_("medicaid card"), N_("medical record"), N_("medical records"), N_("lab results"),
    N_("lab report"), N_("test results"), N_("blood test"), N_("vaccination card"), N_("vaccination record"),
    N_("immunization record"), N_("immunization records"), N_("prescription"), N_("hospital bill"),
    N_("hospital statement"), N_("hospital account"), N_("medical bill"), N_("medical bills"), N_("medical expenses"),
    N_("doctor's bill"), N_("discharge summary"), N_("birth certificate"), N_("certificate of birth"),
    N_("certificate of live birth"), N_("marriage certificate"), N_("marriage license"), N_("adoption papers"),
    N_("adoption decree"), N_("adoption certificate"), N_("receipt"), N_("receipts"), N_("invoice"), N_("paperwork"),
    N_("printed page"), N_("printed document"), N_("document"), N_("documents"), N_("handwritten note"),
    N_("sticky note"), N_("whiteboard"), N_("business card"), N_("price tag"), N_("instruction manual"),
    N_("user manual"), N_("shipping label"), N_("packing slip"), N_("bill of sale"), N_("screenshot"),
    N_("computer screen"), N_("laptop screen"), N_("phone screen"), N_("tablet screen"), N_("tv screen"),
    N_("television screen"), N_("monitor showing"), N_("monitor displaying"), N_("screen showing"),
    N_("screen displaying"), N_("error message"), N_("blue screen"), N_("wiring"), N_("exposed wires"),
    N_("circuit board"), N_("circuit boards"), N_("electrical panel"), N_("electrical box"), N_("electrical outlet"),
    N_("breaker box"), N_("breaker panel"), N_("fuse box"), N_("junction box"), N_("serial number"),
    N_("model number"), N_("barcode"), N_("server rack"), N_("water heater"), N_("furnace"), N_("thermostat"),
    N_("plumbing"), N_("water damage"), N_("disassembled"), N_("internal components"),
)

# A GEDCOM file or a text read into the tree: what was matched, and why (gedcom_checks.py, family_reader.py)
TREES = (
    N_("Only the one name %(name)s is known about them, and nothing in their family agrees."),
    N_("Here they are only %(name)s, and nothing in their family agrees."),
    N_("In the file, %(name)s's %(kin)s is %(other)s (%(ours)s here); here, %(person)s's %(kin)s is %(parent)s."),
    N_("Here, %(person)s is %(name)s's %(kin)s; in the file, %(other)s's %(kin)s is %(parent)s."),
    N_("Born in %(year)s here, and in %(other)s in the file."),
    N_("The file says born in %(year)s, but here %(why)s."),
    N_("Born in %(year)s here, but in the file %(why)s."),
    N_("their %(kin)s %(name)s was born in %(year)s"),
    N_("they are in photos from %(year)s"),
    N_("they died in %(year)s"),
    N_("%(person)s is in photos from %(year)s, named by hand, after the file says they died (%(other)s)."),
    N_("%(person)s is in photos from %(year)s, named by hand, before the file says they were born (%(other)s)."),
    N_("Here, %(name)s is %(person)s's descendant, and the file makes them %(other)s's parent."),
    N_("Here, %(name)s is %(person)s's ancestor, and the file makes them %(other)s's child."),
    N_("Here, %(a)s and %(b)s are %(how)s, and the file makes them a couple."),
    N_("parent and child"),
    N_("grandparent and grandchild"),
    N_("brother and sister"),
    N_("close relatives"),
    N_("%(person)s is also chosen for %(names)s in the file."),
    N_("Found through the family, not by name: %(why)s."),
    N_("%(n)s people in the file are called %(name)s: check that this one is %(person)s."),
    N_("Here, %(person)s's partners are %(names)s; in the file, %(name)s's are %(others)s."),
    N_("%(person)s's %(kin)s here is %(name)s, with the same first name as %(other)s"),
    N_("the only %(kin)s %(person)s has here is %(name)s"),
    N_("%(event)s: %(fact)s here, %(other_fact)s in the file."),
    N_("%(event)s (%(a)s and %(b)s): %(fact)s here, %(other_fact)s in the file."),
    N_("%(person)s is %(sex)s here, and %(was_sex)s in the file."),
    N_("Here they are called %(person)s, and in the file %(name)s."),
    N_("%(person)s's %(kin)s here is %(parent)s; the file gives %(name)s."),
    N_("%(person)s is chosen for %(names)s now."),
    N_("%(names)s in the file fit %(person)s here as well as each other."),
    N_("%(why)s. Not made by itself: %(reason)s"),
    N_("the same person (same UID)"),
    N_("same UID"),
    N_("nobody here like them"),
    N_("you said they are someone else"),
    N_("same name (%(name)s)"),
    N_("only the one name '%(word)s' is the same as '%(name)s'"),
    N_("same first name and surname as %(name)s"),
    N_("name '%(word)s' ≈ '%(name)s'"),
    N_(", but one is %(a)s, the other %(b)s"),
    N_(", but only one is %(a)s"),
    N_(", born %(year)s"),
    N_(", born the same day"),
    N_(", and %(relatives)s match"),
    N_(", and %(relatives)s have the same first names"),
    N_("parents"),
    N_("children"),
    N_("partners"),
    N_("children and parents"),
    N_("children and partners"),
    N_("parents and partners"),
    N_("children and parents and partners"),
    N_("; but two others in the file fit them as well"),
    N_("; %(names)s in the file fit as well"),
    N_("%(name)s: %(sex)s, as in the file (was %(was_sex)s)"),
    N_("%(name)s: the file says %(sex)s, here %(was_sex)s (kept)"),
    N_("%(name)s: the file has another life story, “%(text)s” (the one here kept)"),
    N_("%(name)s: the group “%(group)s”. %(why)s"),
    N_("%(name)s: %(event)s %(date)s in the file, %(ourdate)s here (kept)"),
    N_(". Its note in the file: “%(text)s”"),
    N_("%(name)s: %(event)s %(date)s, as in the file (was %(ourdate)s)"),
    N_("%(name)s: %(event)s in %(place)s, as in the file (was %(other)s)"),
    N_("%(name)s: %(event)s in %(place)s in the file, %(ours)s here (kept)"),
    N_("%(names)s: added as former partners, since one of them has another current partner here"),
    N_("%(name)s: %(parent)s not linked as a parent, as chosen"),
    N_("%(name)s: %(parent)s as a parent in place of %(other)s, as chosen"),
    N_("Of a family with no couple in the file: %(text)s"),
    N_("nobody in the tree like them"),
    N_("%(person)s's %(kin)s in the tree, %(name)s"),
    N_("%(person)s's %(kin)s in the tree"),
    N_("%(kin)s of %(person)s in the tree, %(name)s"),
    N_("%(kin)s of %(person)s in the tree"),
    N_("the only %(kin)s of %(person)s in the tree, %(name)s, by another first name"),
    N_("; but the tree has them as %(person)s's %(kin)s"),
    N_(", and the tree has them as %(relations)s"),
    N_("added from this"),
    N_("Add %(name)s"),
    N_(" (born %(name)s)"),
    N_(" (called %(name)s)"),
    N_("The surname is worked out from the family"),
    N_("The birth name is worked out from the family"),
    N_("%(name)s is male"),
    N_("%(name)s is female"),
    N_("The text has them living, and the tree as having died: check this is the same person."),
    N_("Goes with \"%(text)s\": %(why)s"),
    N_("Full name: %(name)s"),
    N_("Also known as %(name)s"),
    N_("Also known as: %(name)s"),
    N_("Married name: %(name)s"),
    N_("Birth name: %(name)s"),
    N_("Nickname: %(name)s"),
    N_("The text calls them %(name)s"),
    N_("The text spells the surname %(name)s"),
    N_("the tree has %(fact)s"),
    N_("no date or place"),
    N_("no date"),
    N_("%(event)s: %(fact)s"),
    N_("%(event)s in %(place)s"),
    N_("%(name)s died %(died)s"),
    N_("%(name)s has died"),
    N_("Worked out from their age when they died"),
    N_("the text doesn't say how they are related"),
    N_("%(person)s's %(kin)s: the text doesn't say whose child or partner they are"),
    N_("%(name)s is %(person)s's %(kin)s"),
    N_("the tree has %(name)s as %(person)s's child by birth"),
    N_("the tree has %(name)s as %(person)s's child by adoption"),
    N_("the tree has %(name)s as %(person)s's child fostered"),
    N_("the tree has %(name)s as %(person)s's %(kin)s"),
    N_("the tree has %(name)s as his %(kin)s"),
    N_("the tree has %(name)s as her %(kin)s"),
    N_("the tree has %(name)s as their %(kin)s"),
    N_("the text gives %(person)s %(name)s as %(kin)s"),
    N_("the tree already has two parents for %(name)s"),
    N_("%(a)s and %(b)s were together"),
    N_("the tree has them as former partners"),
    N_("The text calls them %(person)s's %(kin)s"),
    N_("%(person)s's parent's son-in-law, with %(person)s's surname"),
    N_("%(person)s's partner since is %(name)s"),
    N_("the tree has %(name)s as %(person)s's partner now"),
    N_("%(person)s's %(kin)s"),
    N_("%(a)s and %(b)s married %(fact)s"),
    N_("%(change)s: only with %(others)s"),
    N_("the text has them as a friend"),
    N_("the text has it only as %(name)s's surname"),
    N_("%(kin)s of %(person)s"),
    N_("sure"),
    N_("likely"),
    N_("unsure"),
    N_("new"),
    N_("chosen"),
    N_("family"),
    N_("ai"),
    N_("uid"),
)

_ENDINGS = ("; ", ", ", ". ", " ")  # a sentence below that starts so goes after another, any number of them


def say(text: str | None) -> str:
    """A sentence the catalog keeps, in the viewer's language; as it is when it isn't one of those above."""
    if not text or i18n.language() == i18n.ENGLISH:
        return text or ""
    return _said(text, i18n.translations(i18n.language()))[1] or text


@functools.lru_cache(4096)
def _said(text: str, _catalog) -> tuple[int, str | None]:
    """How many letters of a sentence are the words of one above, not a name or number in it, and how it is said;
    (0, None) for one it doesn't know. Of the ways to read it (an ending may also be part of a longer sentence), the
    one that knows the most of it. _catalog: the language's, so that each has its own answers."""
    if (whole := gettext(text)) != text:
        return len(text), whole
    best: tuple[int, str | None] = (0, None)
    for own, pattern, message in _patterns()[0]:  # the one with the most words of its own first
        if (m := pattern.fullmatch(text)) and (said := _filled(message, m)) is not None:
            best = own, said
            break
    for own, pattern, message in _patterns()[1]:
        if (m := pattern.search(text)) and m.start() and (end := _filled(message, m)) is not None:
            known, before = _said(text[:m.start()], _catalog)
            if before and own + known > best[0]:
                best = own + known, before + end
    return best


def _filled(message: str, m: re.Match) -> str | None:
    """The translation of a sentence with what m found in its places; None when a place holds what can't go there."""
    values = {}
    for name, value in m.groupdict().items():
        part = _PARTS.get(name)
        values[name] = part[1](value) if part else value
        if values[name] is None:
            return None
    return gettext(message) % values


# What goes in a place, by its name: how it looks, and how it is said (None: it isn't one of those after all). Any
# other name is a person's, a folder's, a model's...: shown as it is.

def _number(text: str) -> str:
    return i18n.number(int(text.replace(",", ""))) if text != "?" else text


def _seconds(text: str) -> str:
    return i18n.number(float(text), len(text.partition(".")[2]))


def _count(text: str) -> int:
    n = re.match(r"[\d,]+", text)
    return int(n[0].replace(",", "")) if n else 1  # "a photo"


def _photos(text: str) -> str:
    return ngettext("%(n)s photo", "%(n)s photos", _count(text)) % {"n": i18n.number(_count(text))}


def _faces(text: str) -> str:
    return ngettext("%(n)s face", "%(n)s faces", _count(text)) % {"n": i18n.number(_count(text))}


def _date(text: str) -> str | None:
    """A date as events.show_date or dates.photo_date wrote it, or 2026-12-26."""
    if re.fullmatch(r"\d{4}-\d\d-\d\d( \d\d:\d\d)?", text):
        return i18n.date(text)
    if m := re.fullmatch(r"in (\d{4})", text):
        return gettext("in %(year)s") % {"year": m[1]}
    if m := re.fullmatch(r"(\d{4}) and (\d{4})", text):
        return gettext("%(year)s and %(other)s") % {"year": m[1], "other": m[2]}
    for read in (lambda: events.say_date(events.parse_date(text).gedcom), lambda: dates.say_date(text)):
        try:
            if said := read():
                return said
        except ValueError:
            pass
    return None


def _or_as_it_is(said):
    return lambda text: said(text) or text


def _fact(text: str) -> str:
    """A date and a place, or either: "June 2, 1930 in Lima, Ohio", "1930, Lima, Ohio"."""
    for m in re.finditer(r",? in |, |$", text):
        if m.start() and (said := _date(text[:m.start()])):
            return ", ".join(filter(None, (said, text[m.end():])))
    return _said_or_same(text.removeprefix("in "))


def _event(text: str) -> str | None:
    """A life event as the tree calls it, a capital or not: "Burial", "married", "lived in Salem"."""
    if text in _event_names():
        return gettext(text)
    if (label := text[:1].upper() + text[1:]) in _event_names() or (label := text.title()) in _event_names():
        said = gettext(label)
        return said[:1].lower() + said[1:]
    return _said(text, i18n.translations(i18n.language()))[1]


@functools.cache
def _event_names() -> frozenset:
    return frozenset((*events.PERSON_EVENTS.values(), *events.COUPLE_EVENTS.values()))


def _kin(text: str) -> str | None:
    said = kin_words.say(text)
    return said if said != text else None


def _names(text: str) -> str:
    return i18n.joined(re.split(r", | and ", text))


def _relations(text: str) -> str:
    return i18n.joined([_said_or_same(t) for t in text.split(" and ")])


def _said_or_same(text: str) -> str:
    return _said(text, i18n.translations(i18n.language()))[1] or text


_COUNT = (r"\d[\d,]*|\?", _number)
_SOME_DATE = (r".+?", _or_as_it_is(_date))
_SENTENCE = (r".+", _said_or_same)
_PARTS = {
    **dict.fromkeys(("n", "m", "of", "left", "failed", "took"), _COUNT),
    "secs": (r"\d+(?:\.\d+)?", _seconds),
    "photos": (r"[\d,]+ photos?|a photo", _photos),
    "faces": (r"[\d,]+ faces?|a face", _faces),
    "year": (r"\d{4}", str), "status": (r"\d+", str),
    "date": _SOME_DATE, "ourdate": _SOME_DATE, "born": _SOME_DATE, "died": _SOME_DATE, "time": _SOME_DATE,
    "fact": (r".+?", _fact), "other_fact": (r".+?", _fact),
    "event": (r".+?", _event), "kin": (r".+?", _kin), "label": (r".+?", _or_as_it_is(_kin)),
    "kind": (r".+?", gettext), "sex": (r".+?", gettext), "was_sex": (r".+?", gettext),
    "service": (r"[A-Z][\w ]+", gettext),
    "names": (r".+?", _names), "people": (r".+?", _names), "children": (r".+?", _names),
    "relations": (r".+?", _relations), "relatives": (r"[a-z ]+", _relations),
    "how": (r"[a-z ]+", _said_or_same), "what": (r".+?", _said_or_same), "change": (r".+?", _said_or_same),
    "why": _SENTENCE, "reason": _SENTENCE, "said": (r".+?", _said_or_same),
}


@functools.cache
def _patterns() -> tuple[list, list]:
    """The sentences with places in them, and the endings, each as a pattern of the English and the message: what
    says the most in words of its own first, so that "Tagged a photo “%(tag)s”" comes before "%(file)s: %(why)s"."""
    whole, endings = [], []
    for message in (*CHANGES, *ACTIVITY, *PROBLEMS, *CLEANUP, *TREES):
        ending = message.startswith(_ENDINGS)
        if not ending and "%(" not in message:
            continue  # said by gettext as it is
        seen, pattern = set(), ""
        for text, name in re.findall(r"([^%]+|%%)|%\((\w+)\)s", message):
            if text:
                pattern += re.escape(text.replace("%%", "%"))
            elif name in seen:
                pattern += f"(?P={name})"
            else:
                seen.add(name)
                pattern += f"(?P<{name}>{_PARTS[name][0] if name in _PARTS else '.+?'})"
        own = len(re.sub(r"%\(\w+\)s", "", message))
        read = re.compile(pattern + (r"\Z" if ending else ""), re.DOTALL)
        (endings if ending else whole).append((own, read, message))
    return sorted(whole, key=lambda s: -s[0]), endings
