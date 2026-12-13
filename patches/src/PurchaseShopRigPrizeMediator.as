package gaia.moga.shop.view
{
   import com.gaiaonline.monster.events.PanelsEvent;
   import com.gaiaonline.monster.events.StoreEvent;
   import com.gaiaonline.monster.events.TrackingEvent;
   import com.gaiaonline.monster.model.PlayerModel;
   import gaia.moga.shop.events.ShopEvent;
   import gaia.moga.shop.service.PurchaseShopRIGProcess;
   import org.robotlegs.mvcs.Mediator;

   public class PurchaseShopRigPrizeMediator extends Mediator
   {

      [Inject]
      public var view:PurchaseShopRIGPrize;

      [Inject]
      public var player:PlayerModel;

      private var isSuper:Boolean;

      public function PurchaseShopRigPrizeMediator()
      {
         super();
      }

      override public function onRegister() : void
      {
         this.view.confirm.add(this.onConfirm);
         this.view.confirmSuper.add(this.onConfirmSuper);
         this.view.close.addOnce(this.onClose);
         this.view.fadeOutComplete.addOnce(this.fadeOutComplete);
         var _loc1_:String = this.player.getFeature("super_rig");
         if(_loc1_ == "a")
         {
            this.view.showSuperButton(true);
         }
         else
         {
            this.view.showSuperButton(false);
         }
      }

      override public function onRemove() : void
      {
         this.view.confirm.remove(this.onConfirm);
         this.view.close.remove(this.onClose);
      }

      private function onConfirm() : void
      {
         this.isSuper = false;
         this.view.fadeOut();
      }

      private function onConfirmSuper() : void
      {
         this.isSuper = true;
         this.view.fadeOut();
      }

      // PATCH: closing a prize screen shows the next prize of a 10-spin, if any are left.
      private function onClose() : void
      {
         dispatch(new PanelsEvent(PanelsEvent.REMOVE_OVERLAY,this.view));
         this.showNext();
      }

      private function showNext() : Boolean
      {
         if(PurchaseShopRIGProcess.queue.length == 0)
         {
            return false;
         }
         dispatch(new ShopEvent(ShopEvent.SHOW_RIG_PRIZE,PurchaseShopRIGProcess.queue.shift()));
         return true;
      }

      private function fadeOutComplete() : void
      {
         // PATCH: while a 10-spin still has prizes to show, the spin-again buttons just move on to the next one.
         dispatch(new PanelsEvent(PanelsEvent.REMOVE_OVERLAY,this.view));
         if(this.showNext())
         {
            return;
         }
         if(this.isSuper)
         {
            dispatch(new StoreEvent(StoreEvent.BUY_SUPER_RIG));
            dispatch(new TrackingEvent(TrackingEvent.TRACK,"buy_katana_repeat_super"));
         }
         else
         {
            dispatch(new StoreEvent(StoreEvent.BUY_RIG));
            dispatch(new TrackingEvent(TrackingEvent.TRACK,"buy_katana_repeat_reg"));
         }
      }
   }
}

